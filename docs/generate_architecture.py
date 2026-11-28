#!/usr/bin/env python3
"""Generate the architecture figures and tables from docs/architecture.json.

The manifest owns every node and edge of the graphs in the registered developer tours,
each with source and check citations. This script verifies symbol presence
and test/rule definitions, renders each graph to Graphviz dot text, renders that dot to SVG with the installed
`dot`, stamps the SVG with the hash of its dot text, and writes the figure
embed plus the node and edge tables into the marked regions of the document.

  generate_architecture.py             write dot files, SVGs and document regions
  generate_architecture.py --skip-svg  write dot files and document regions only
  generate_architecture.py --check     verify every copy without writing

`--check` needs no Graphviz: an SVG is checked by its stamp, which names the
hash of the dot text it was rendered from. Rendering needs `dot` on PATH.

Generator invariants: this generator holds G1 to G10 directly and G11 through the shared prose-link rule, as stated under Generator
contracts in tests/suites/source_drift/README.md.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # --check must not create import caches.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from generator_common import citation, cited_paths, require_test, DURATION_SIZE_RE, LIMIT_RE, strings, format_value, render_spans, span_problems
import generate_limits
import markdown_reader

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_NAME = "docs/architecture.json"
GENERATOR_NAME = "docs/generate_architecture.py"
SPAN_DOCUMENTS = ("docs/ARCHITECTURE.md", "docs/WORKER.md")
# What a run reads besides the files the manifests cite and the figures: this generator and its helpers, the
# limits manifest it resolves placeholders through, and the span documents. The reader's files are added by input_paths.
INPUTS = ("docs/publication.py", GENERATOR_NAME, "docs/generator_common.py", "docs/generate_limits.py", "docs/repository_tree.py", "docs/limits.json", "tests/catalog.json",
          MANIFEST_NAME, *SPAN_DOCUMENTS)
REGION_START = "<!-- BEGIN GENERATED ARCHITECTURE GRAPH {graph} -->"
REGION_END = "<!-- END GENERATED ARCHITECTURE GRAPH {graph} -->"
STAMP_RE = re.compile(r"<!-- architecture\.json graph (\S+); dot sha256 ([0-9a-f]{64}) -->")
ID_RE = re.compile(r"[a-z][a-z0-9_]*")
EDGE_ID_RE = re.compile(r"[A-Z][0-9]+")
FILE_RE = re.compile(r"[a-z][a-z0-9-]*")


def unique_object(pairs):
    seen = set()
    for key, _ in pairs:
        if key in seen:
            raise ValueError(f"duplicate key {key!r}")
        seen.add(key)
    return dict(pairs)


def _citation(owner, key, ref, root):
    expected = {"path", "symbol", "form"} if key == "checks" else {"path", "symbol"}
    if key == "checks" and owner.startswith("worker_capabilities."):
        expected.add("scope")
    if not isinstance(ref, dict) or set(ref) != expected:
        raise ValueError(f"{owner}: malformed {key} reference")
    if "scope" in ref and (not isinstance(ref["scope"], str) or not ref["scope"].strip()):
        raise ValueError(f"{owner}: empty assertion scope")
    citation(ref, root, check=key == "checks")


def _facts(owner, facts):
    if not isinstance(facts, dict):
        raise ValueError(f"{owner}: facts must be an object")
    for key, value in facts.items():
        if not key.strip() or not isinstance(value, str) or not value.strip():
            raise ValueError(f"{owner}: empty fact {key!r}")


def _attrs(owner, attrs):
    if not isinstance(attrs, dict):
        raise ValueError(f"{owner}: style attributes must be an object")
    for key, value in attrs.items():
        if not re.fullmatch(r"[a-z]+", key) or not isinstance(value, str):
            raise ValueError(f"{owner}: bad style attribute {key!r}")


def figure_paths(root):
    """The dot and svg files of every graph, in its document's directory; discovery only."""
    try:
        data = json.loads((Path(root) / MANIFEST_NAME).read_text())
        found = set()
        for graph in data["graphs"]:
            document = graph.get("document", data["document"])
            found.add(document)
            found.update(f"{Path(document).parent.as_posix()}/{graph['file']}{suffix}" for suffix in (".dot", ".svg"))
        return found
    except (OSError, ValueError, TypeError, KeyError):
        return set()


def input_paths(root):
    """Every path a run reads under root; discovery only, so a malformed manifest still reaches load_manifest."""
    root = Path(root)
    return sorted({*INPUTS, *markdown_reader.source_files(root), *cited_paths(root / "docs/limits.json"),
                   *cited_paths(root / MANIFEST_NAME), *figure_paths(root)})


def load_manifest(path: Path, root: Path = ROOT):
    """The validated manifest; loads and validates the limits it resolves placeholders through."""
    return _load_manifest(path, root, generate_limits.load_limits(root / "docs/limits.json", root))


def _load_manifest(path: Path, root: Path, limits):
    """One invocation's manifest validation against limits the caller has just loaded and validated."""
    data = json.loads(path.read_text(), object_pairs_hook=unique_object)
    if set(data) != {"schema_version", "document", "styles", "graphs"} or data["schema_version"] != 4:
        raise ValueError("expected architecture manifest schema_version 4")
    known_limits = {row["id"] for row in limits}
    for text in strings(data):
        if DURATION_SIZE_RE.search(text):
            raise ValueError(f"literal duration or size: {text}")
        if "{limit:" in LIMIT_RE.sub("", text):
            raise ValueError(f"malformed limit placeholder: {text}")
        for ident in LIMIT_RE.findall(text):
            if ident not in known_limits:
                raise ValueError(f"unknown limit placeholder: {ident}")
    validate_destination(data["document"])
    styles = data["styles"]
    if set(styles) != {"node_kinds", "edge_kinds"}:
        raise ValueError("styles must define node_kinds and edge_kinds")
    for group in ("node_kinds", "edge_kinds"):
        for kind, attrs in styles[group].items():
            if not ID_RE.fullmatch(kind):
                raise ValueError(f"invalid style kind {kind!r}")
            _attrs(f"styles.{group}.{kind}", attrs)
    if not isinstance(data["graphs"], list) or not data["graphs"]:
        raise ValueError("graphs must be a nonempty list")
    graph_ids, files, edge_ids = set(), set(), set()
    for graph in data["graphs"]:
        expected = {"id", "title", "file", "rankdir", "clusters", "nodes", "edges", "node_facts", "edge_facts"}
        if not expected <= set(graph) or not set(graph) <= expected | {"document"}:
            raise ValueError(f"graph {graph.get('id')}: unexpected/missing fields")
        validate_destination(graph.get("document", data["document"]))
        gid = graph["id"]
        if not ID_RE.fullmatch(gid) or gid in graph_ids:
            raise ValueError(f"invalid/duplicate graph id {gid!r}")
        graph_ids.add(gid)
        if not FILE_RE.fullmatch(graph["file"]) or graph["file"] in files:
            raise ValueError(f"{gid}: invalid/duplicate file {graph['file']!r}")
        files.add(graph["file"])
        if not isinstance(graph["title"], str) or not graph["title"].strip():
            raise ValueError(f"{gid}: empty title")
        if graph["rankdir"] not in {"LR", "TB"}:
            raise ValueError(f"{gid}: rankdir must be LR or TB")
        if not isinstance(graph["nodes"], list) or not graph["nodes"]:
            raise ValueError(f"{gid}: nodes must be a nonempty list")
        node_ids = set()
        for node in graph["nodes"]:
            fields = {"id", "label", "kind", "facts", "sources", "checks"}
            if not fields <= set(node) or not set(node) <= fields | {"note"}:
                raise ValueError(f"{gid}: node {node.get('id')}: unexpected/missing fields")
            nid = node["id"]
            if not ID_RE.fullmatch(nid) or nid in node_ids:
                raise ValueError(f"{gid}: invalid/duplicate node id {nid!r}")
            node_ids.add(nid)
            owner = f"{gid}.{nid}"
            if not isinstance(node["label"], str) or not node["label"].strip():
                raise ValueError(f"{owner}: empty label")
            if node["kind"] not in styles["node_kinds"]:
                raise ValueError(f"{owner}: unknown node kind {node['kind']!r}")
            _facts(owner, node["facts"])
            _citations(owner, node, root)
        if not isinstance(graph["edges"], list):
            raise ValueError(f"{gid}: edges must be a list")
        for edge in graph["edges"]:
            fields = {"id", "from", "to", "kind", "label", "sources", "checks"}
            if not fields <= set(edge) or not set(edge) <= fields | {"facts", "note", "short"}:
                raise ValueError(f"{gid}: edge {edge.get('id')}: unexpected/missing fields")
            eid = edge["id"]
            if not EDGE_ID_RE.fullmatch(eid) or eid in edge_ids:
                raise ValueError(f"{gid}: invalid/duplicate edge id {eid!r}")
            edge_ids.add(eid)
            owner = f"{gid}.{eid}"
            for end in ("from", "to"):
                if edge[end] not in node_ids:
                    raise ValueError(f"{owner}: unknown node {edge[end]!r}")
            if edge["kind"] not in styles["edge_kinds"]:
                raise ValueError(f"{owner}: unknown edge kind {edge['kind']!r}")
            if not isinstance(edge["label"], str) or not edge["label"].strip():
                raise ValueError(f"{owner}: empty label")
            _facts(owner, edge.get("facts", {}))
            if "short" in edge and (not isinstance(edge["short"], str) or not edge["short"].strip()):
                raise ValueError(f"{owner}: empty short label")
            _citations(owner, edge, root)
        for group in ("node", "edge"):
            declaration = graph[group + "_facts"]
            if (not isinstance(declaration, list) or
                    any(not isinstance(k, str) or not k.strip() for k in declaration) or
                    len(declaration) != len(set(declaration))):
                raise ValueError(f"{gid}: invalid {group} fact declaration")
            used = {key for item in graph[group + "s"] for key in item.get("facts", {})}
            if set(declaration) != used:
                raise ValueError(f"{gid}: undeclared or unused {group} fact keys")
        if not isinstance(graph["clusters"], list):
            raise ValueError(f"{gid}: clusters must be a list")
        clustered = set()
        for cluster in graph["clusters"]:
            if (not {"id", "label", "nodes"} <= set(cluster) or
                    not set(cluster) <= {"id", "label", "nodes", "label_position"} or
                    not ID_RE.fullmatch(cluster["id"])):
                raise ValueError(f"{gid}: malformed cluster")
            if cluster.get("label_position", "top") not in {"top", "bottom"}:
                raise ValueError(f"{gid}: invalid cluster label position")
            if not isinstance(cluster["nodes"], list) or not cluster["nodes"]:
                raise ValueError(f"{gid}: cluster {cluster['id']} lists no nodes")
            for nid in cluster["nodes"]:
                if nid not in node_ids or nid in clustered:
                    raise ValueError(f"{gid}: cluster {cluster['id']}: unknown or repeated node {nid!r}")
                clustered.add(nid)
    forbidden = {MANIFEST_NAME, *SPAN_DOCUMENTS}
    forbidden.update(str(Path(graph_document(data, g)).parent / (g["file"] + suffix))
                     for g in data["graphs"] for suffix in (".dot", ".svg"))
    for graph in data["graphs"]:
        for item in graph["nodes"] + graph["edges"]:
            for key in ("sources", "checks"):
                for ref in item[key]:
                    if Path(ref["path"]).as_posix() in forbidden:
                        raise ValueError(f"self-citation: {ref['path']}")
    return data


def validate_destination(name):
    if not isinstance(name, str):
        raise ValueError("document must be a repository-relative Markdown path")
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or path.suffix != ".md" or path.as_posix() != name:
        raise ValueError("document must be a canonical repository-relative Markdown path")
    if name not in SPAN_DOCUMENTS:
        raise ValueError("document is not registered for architecture spans")


def graph_document(manifest, graph):
    return graph.get("document", manifest["document"])


def _citations(owner, item, root):
    for key in ("sources", "checks"):
        if not isinstance(item[key], list):
            raise ValueError(f"{owner}: {key} must be a list")
        for ref in item[key]:
            _citation(owner, key, ref, root)
    # A source-only worker fact must not acquire an unrelated test citation just
    # to fill a required cell. Nonempty lists still need an actual test/rule.
    if item["checks"] or not owner.startswith("worker_capabilities."):
        require_test(owner, item["checks"])
    if not item["sources"]:
        raise ValueError(f"{owner}: at least one source citation is required")
    if "note" in item and (not isinstance(item["note"], str) or not item["note"].strip()):
        raise ValueError(f"{owner}: empty note")


# ---- rendering ---------------------------------------------------------------

def esc(text):
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def nodes_heading(graph):
    return f"{graph['title']} nodes"


def edges_heading(graph):
    return f"{graph['title']} edges"


def _attr_text(attrs):
    return ", ".join(f'{k}="{esc(v)}"' for k, v in attrs.items())


def limit_ids(item):
    return sorted({ident for text in strings(item) for ident in LIMIT_RE.findall(text)})


def resolve_graph(graph, limits):
    values = {row["id"]: format_value(row["value"], row["unit"]) for row in limits}
    def resolve(value):
        if isinstance(value, str):
            return LIMIT_RE.sub(lambda match: values[match[1]], value)
        if isinstance(value, list):
            return [resolve(item) for item in value]
        if isinstance(value, dict):
            return {key: resolve(item) for key, item in value.items()}
        return value
    return resolve(graph)


def render_dot(graph, styles, document_name, limits=None):
    limits = limits if limits is not None else generate_limits.load_limits(ROOT / "docs/limits.json")
    graph = resolve_graph(graph, limits)
    lines = [f"digraph {graph['id']} {{"]
    lines.append(
        f'    graph [rankdir={graph["rankdir"]}, bgcolor="white", fontname="Helvetica", fontsize=11, '
        f'label="{esc(graph["title"])}", labelloc=t, pad=0.3, nodesep=0.35, ranksep=0.6];'
    )
    lines.append('    node [fontname="Helvetica", fontsize=10];')
    lines.append('    edge [fontname="Helvetica", fontsize=9];')
    node_url = f"{document_name}#{markdown_reader.slug(nodes_heading(graph))}"
    edge_url = f"{document_name}#{markdown_reader.slug(edges_heading(graph))}"
    for cluster in graph["clusters"]:
        lines.append(f"    subgraph cluster_{cluster['id']} {{")
        lines.append(f'        label="{esc(cluster["label"])}"; style=dashed; color="#888888"; fontsize=10;')
        if "label_position" in cluster:
            lines.append('        labelloc=' + ('b' if cluster["label_position"] == "bottom" else 't') + ';')
        for nid in cluster["nodes"]:
            lines.append(f"        {nid};")
        lines.append("    }")
    for node in graph["nodes"]:
        attrs = dict(styles["node_kinds"][node["kind"]])
        attrs["label"] = f"{node['label']}\n{node['id']}"
        attrs["URL"] = node_url
        attrs["tooltip"] = f"{node['id']}: {node['label']}" + " | " + "; ".join(node["facts"].values()) + " " + node.get("note", "")
        lines.append(f"    {node['id']} [{_attr_text(attrs)}];")
    for edge in graph["edges"]:
        attrs = dict(styles["edge_kinds"][edge["kind"]])
        # The figure shows the id and a short label; the table beside it holds the full edge text.
        attrs["label"] = f"{edge['id']} {edge['short']}" if "short" in edge else edge["id"]
        attrs["URL"] = edge_url
        attrs["tooltip"] = f"{edge['id']}: {edge['label']}" + " | " + "; ".join(edge.get("facts", {}).values()) + " " + edge.get("note", "")
        lines.append(f"    {edge['from']} -> {edge['to']} [{_attr_text(attrs)}];")
    lines.append("}")
    return "\n".join(lines) + "\n"


def dot_hash(dot_text):
    return hashlib.sha256(dot_text.encode("utf-8")).hexdigest()


def stamp(graph_id, dot_text):
    return f"<!-- architecture.json graph {graph_id}; dot sha256 {dot_hash(dot_text)} -->"


def stamp_svg(svg_text, graph_id, dot_text):
    first, _, rest = svg_text.partition("\n")
    return f"{first}\n{stamp(graph_id, dot_text)}\n{rest}"


def svg_stamp_matches(svg_text, graph_id, dot_text):
    match = STAMP_RE.search(svg_text)
    return bool(match) and match.group(1) == graph_id and match.group(2) == dot_hash(dot_text)


def cell(text):
    return text.replace("|", "\\|").replace("\n", " ")


def reference(ref):
    # Repository-relative paths in JSON become document-relative links here.
    return f"[`{ref['symbol']}`](../{ref['path']})"


def _citation_cell(refs):
    return "; ".join(reference(ref) + (" — " + ref["scope"] if "scope" in ref else "")
                     for ref in refs) if refs else "none"


def _table(header, rows):
    out = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    for row in rows:
        out.append("| " + " | ".join(cell(c) for c in row) + " |")
    return "\n".join(out)


def _fact_columns(items):
    columns = []
    for item in items:
        for key in item.get("facts", {}):
            if key not in columns:
                columns.append(key)
    return columns


def render_region(graph, document_name, limits=None):
    limits = limits if limits is not None else generate_limits.load_limits(ROOT / "docs/limits.json")
    sections = {row["id"]: markdown_reader.slug(generate_limits.SECTIONS[row["section"]]) for row in limits}
    links = {item["id"]: "; ".join(f"[`{ident}`](LIMITS.md#{sections[ident]})" for ident in limit_ids(item))
             for item in graph["nodes"] + graph["edges"]}
    graph = resolve_graph(graph, limits)
    svg = f"{graph['file']}.svg"
    dot = f"{graph['file']}.dot"
    manifest = Path(MANIFEST_NAME).name
    generator = Path(GENERATOR_NAME).name
    if graph["id"] == "worker_capabilities":
        caption_scope = (
            "Figure IDs correspond to the table IDs. Sources support the implementation account. "
            "Check citations state their assertion scope; remaining facts have source support only. "
            "The generator checks source-symbol presence, resolves cited definitions and requires nonempty scope text; "
            "the relevance of each assertion is reviewed, not mechanically established.")
        summary_scope = "; source-symbol presence and cited definitions checked"
        checks_heading = "Checks and assertion scope"
    else:
        caption_scope = (
            "The ids in the figure are the ids in the tables below, and each row cites the source "
            "symbol that implements it and the test or rule the manifest names for it. Symbol presence "
            "and test definition are verified; whether a test asserts the row is not verified.")
        summary_scope = (", with symbol presence and test definition verified; "
                         "whether a test asserts the row is not verified")
        checks_heading = "Checks"
    parts = [
        f"![{graph['title']}]({svg})",
        "",
        f"*Figure: {graph['title'].lower()}. Generated from [{manifest}]({manifest}) by "
        f"[{generator}]({generator}); dot source in [{dot}]({dot}). {caption_scope}*",
        "",
        "<details>",
        f"<summary>{graph['title']}: {len(graph['nodes'])} nodes and {len(graph['edges'])} edges"
        f"{summary_scope}</summary>",
        "",
        f"#### {nodes_heading(graph)}",
        "",
    ]
    columns = graph["node_facts"]
    rows = []
    for node in graph["nodes"]:
        row = [node["id"], node["label"], node["kind"]]
        row += [node["facts"].get(c, "") for c in columns]
        row += [_citation_cell(node["sources"]), _citation_cell(node["checks"]) if node["checks"] else "Source only; no assertion cited", links[node["id"]]]
        rows.append(row)
    parts.append(_table(["Id", "Node", "Kind", *columns, "Sources", checks_heading, "Limits"], rows))
    parts += ["", f"#### {edges_heading(graph)}", ""]
    columns = graph["edge_facts"]
    rows = []
    for edge in graph["edges"]:
        row = [edge["id"], edge["from"], edge["to"], edge["kind"], edge["label"]]
        row += [edge.get("facts", {}).get(c, "") for c in columns]
        row += [_citation_cell(edge["sources"]), _citation_cell(edge["checks"]) if edge["checks"] else "Source only; no assertion cited", links[edge["id"]]]
        rows.append(row)
    parts.append(_table(["Id", "From", "To", "Kind", "Edge", *columns, "Sources", checks_heading, "Limits"], rows))
    notes = [(n["id"], n["note"]) for n in graph["nodes"] if "note" in n]
    notes += [(e["id"], e["note"]) for e in graph["edges"] if "note" in e]
    if notes:
        parts += ["", "Notes:", ""]
        parts += [f"- `{ident}`: {note}" for ident, note in notes]
    unpinned = [n["id"] for n in graph["nodes"] if not n["checks"]]
    unpinned += [e["id"] for e in graph["edges"] if not e["checks"]]
    parts.append("")
    if unpinned:
        parts.append("Claims without a cited check: " + ", ".join(f"`{i}`" for i in unpinned) + ".")
    else:
        parts.append("Every node and edge above cites at least one test or rule.")
    parts += ["", "</details>"]
    return "\n".join(parts)


def block_bounds(text, start, end):
    if text.count(start) != 1 or text.count(end) != 1 or text.index(end) < text.index(start):
        raise ValueError(f"expected exactly one ordered block: {start} ... {end}")
    return text.index(start), text.index(end) + len(end)


def replace_block(text, start, end, body):
    begin, finish = block_bounds(text, start, end)
    return text[:begin] + start + "\n" + body + "\n" + end + text[finish:]


def span_values(manifest):
    graphs = manifest["graphs"]
    values = {"graphs": len(graphs), "nodes": sum(len(g["nodes"]) for g in graphs),
              "edges": sum(len(g["edges"]) for g in graphs),
              "unpinned": sum(not item["checks"] for g in graphs for item in g["nodes"] + g["edges"])}
    for document in SPAN_DOCUMENTS:
        values[f"documents.{Path(document).stem.lower()}.graphs"] = sum(
            graph_document(manifest, g) == document for g in graphs)
    for graph in graphs:
        values[graph["id"] + ".nodes"] = len(graph["nodes"])
        values[graph["id"] + ".edges"] = len(graph["edges"])
        for kind in sorted({node["kind"] for node in graph["nodes"]}):
            values[f"{graph['id']}.kinds.{kind}"] = sum(node["kind"] == kind for node in graph["nodes"])
    return {name: format_value(value) for name, value in values.items()}


def render_document(text, manifest, limits=None, document=None):
    document = document or manifest["document"]
    text = render_spans(text, "architecture", span_values(manifest), document)
    document_name = Path(document).name
    graphs = [g for g in manifest["graphs"] if graph_document(manifest, g) == document]
    expected = {g["id"] for g in graphs}
    for marker in re.findall(r"<!-- (?:BEGIN|END) GENERATED ARCHITECTURE GRAPH (\S+) -->", text):
        if marker not in expected:
            raise ValueError(f"{document}: unknown or misrouted graph marker {marker}")
    for graph in graphs:
        start = REGION_START.format(graph=graph["id"])
        end = REGION_END.format(graph=graph["id"])
        text = replace_block(text, start, end, render_region(graph, document_name, limits))
    return text


def render_svg(dot_text):
    tool = shutil.which("dot")
    if tool is None:
        raise RuntimeError("Graphviz `dot` is not on PATH; install Graphviz or pass --skip-svg")
    result = subprocess.run([tool, "-Tsvg"], input=dot_text, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise RuntimeError(f"dot failed: {result.stderr.strip()}")
    return result.stdout


# ---- commands -----------------------------------------------------------------

def expected_outputs(root: Path, manifest):
    """Every file this generator owns, with the text it should hold (SVGs by stamp)."""
    limits = generate_limits.load_limits(root / "docs/limits.json", root)
    outputs = {}
    for graph in manifest["graphs"]:
        document_path = root / graph_document(manifest, graph)
        document_name = document_path.name
        dot_text = render_dot(graph, manifest["styles"], document_name, limits)
        outputs[document_path.parent / f"{graph['file']}.dot"] = dot_text
    return outputs


def check(root: Path):
    # One validated limits value serves the manifest's validation and every rendering of this invocation.
    limits = generate_limits.load_limits(root / "docs/limits.json", root)
    manifest = _load_manifest(root / MANIFEST_NAME, root, limits)
    problems = []
    for graph in manifest["graphs"]:
        document_path = root / graph_document(manifest, graph)
        document_name = document_path.name
        dot_text = render_dot(graph, manifest["styles"], document_name, limits)
        dot_path = document_path.parent / f"{graph['file']}.dot"
        svg_path = document_path.parent / f"{graph['file']}.svg"
        if not dot_path.is_file() or dot_path.read_text() != dot_text:
            problems.append(f"{dot_path.relative_to(root)}: stale or missing; regenerate")
        if not svg_path.is_file():
            problems.append(f"{svg_path.relative_to(root)}: missing; regenerate with dot")
        elif not svg_stamp_matches(svg_path.read_text(errors="replace"), graph["id"], dot_text):
            problems.append(f"{svg_path.relative_to(root)}: stamp does not name the current dot text; re-render")
    for document in SPAN_DOCUMENTS:
        document_path = root / document
        if not document_path.is_file():
            problems.append(f"{document}: missing")
            continue
        text = document_path.read_text()
        try:
            problems.extend(f"{document}: {p}" for p in span_problems(text, "architecture", span_values(manifest), document))
            if render_document(text, manifest, limits, document) != text:
                problems.append(f"{document}: generated regions are stale; regenerate")
        except ValueError as error:
            problems.append(f"{document}: {error}")
    nodes = sum(len(g["nodes"]) for g in manifest["graphs"])
    edges = sum(len(g["edges"]) for g in manifest["graphs"])
    summary = (f"architecture manifest: {len(manifest['graphs'])} graphs, {nodes} nodes, {edges} edges; "
               f"dot files, svg stamps and document regions current")
    return problems, summary


def write(root: Path, skip_svg: bool):
    limits = generate_limits.load_limits(root / "docs/limits.json", root)
    manifest = _load_manifest(root / MANIFEST_NAME, root, limits)
    pending = {}
    # Validate every destination before rendering, and finish all rendering before writing.
    for document in SPAN_DOCUMENTS:
        document_path = root / document
        text = document_path.read_text()
        rendered = render_document(text, manifest, limits, document)
        if rendered != text:
            pending[document_path] = rendered
    for graph in manifest["graphs"]:
        document_path = root / graph_document(manifest, graph)
        document_name = document_path.name
        dot_text = render_dot(graph, manifest["styles"], document_name, limits)
        dot_path = document_path.parent / f"{graph['file']}.dot"
        if not dot_path.is_file() or dot_path.read_text() != dot_text:
            pending[dot_path] = dot_text
        if not skip_svg:
            svg_path = document_path.parent / f"{graph['file']}.svg"
            if not svg_path.is_file() or not svg_stamp_matches(svg_path.read_text(errors="replace"), graph["id"], dot_text):
                pending[svg_path] = stamp_svg(render_svg(dot_text), graph["id"], dot_text)
    # Finish validation and rendering before publishing any changed copy.
    for path, content in pending.items():
        path.write_text(content)
        print(f'wrote {path.relative_to(root)}', flush=True)
    return list(pending)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="verify every generated copy; write nothing")
    mode.add_argument("--skip-svg", action="store_true", help="write dot files and document regions; leave SVGs")
    args = parser.parse_args()
    try:
        if args.check:
            problems, summary = check(ROOT)
            if problems:
                print("architecture documentation is stale:", file=sys.stderr)
                for problem in problems:
                    print(f"  {problem}", file=sys.stderr)
                print(f"run: tests/lib/python.sh {GENERATOR_NAME}", file=sys.stderr)
                return 1
            print(f"ok: {summary}")
            return 0
        written = write(ROOT, args.skip_svg)
        print(f"ok: {len(written)} file(s) regenerated" if written else "ok: wrote nothing")
        return 0
    except (ValueError, RuntimeError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
