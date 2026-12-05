"""Tests for the standalone study-guide web server."""

from __future__ import annotations

import importlib.util
import io
import json
import re
import sys
from pathlib import Path

from src.quiz_bank import concept_titles, slugify


def import_serve_module():
    """Import the repo-root serve.py module for direct testing."""
    repo_root = Path(__file__).resolve().parent.parent
    module_path = repo_root / "serve.py"
    spec = importlib.util.spec_from_file_location("swe_study_guide_serve", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


serve_module = import_serve_module()


def _write_topic(content_root: Path, tech: str, topic: str, files: dict[str, str]) -> None:
    topic_dir = content_root / tech / topic
    topic_dir.mkdir(parents=True)
    for name, text in files.items():
        (topic_dir / name).write_text(text, encoding="utf-8")


def test_build_content_index_has_drills_when_drills_md_present(monkeypatch, tmp_path: Path) -> None:
    content = tmp_path / "content"
    _write_topic(
        content,
        "01_Algorithms",
        "01_Complexity",
        {"notes.md": "# Notes\n", "concepts.md": "## Concept\n", "drills.md": "## Drill\n"},
    )
    monkeypatch.setattr(serve_module, "CONTENT_DIR", content)

    topic = serve_module.build_content_index()["technologies"][0]["topics"][0]

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"


def test_build_content_index_has_drills_false_when_drills_md_absent(monkeypatch, tmp_path: Path) -> None:
    content = tmp_path / "content"
    _write_topic(
        content,
        "01_Algorithms",
        "02_Sorting",
        {"notes.md": "# Notes\n", "concepts.md": "## Concept\n"},
    )
    monkeypatch.setattr(serve_module, "CONTENT_DIR", content)

    topic = serve_module.build_content_index()["technologies"][0]["topics"][0]

    assert topic["hasDrills"] is False
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"


def test_build_content_index_excludes_drills_md_from_notes_candidates(monkeypatch, tmp_path: Path) -> None:
    content = tmp_path / "content"
    _write_topic(
        content,
        "01_Algorithms",
        "03_Graphs",
        {"overview.md": "# Overview\n", "concepts.md": "## Concept\n", "drills.md": "## Drill\n"},
    )
    monkeypatch.setattr(serve_module, "CONTENT_DIR", content)

    topic = serve_module.build_content_index()["technologies"][0]["topics"][0]

    assert topic["notesFile"] == "overview.md"
    assert topic["hasDrills"] is True


def test_build_content_index_drills_only_topic_has_no_notes_file(monkeypatch, tmp_path: Path) -> None:
    content = tmp_path / "content"
    _write_topic(content, "01_Algorithms", "04_Heaps", {"drills.md": "## Drill\n"})
    monkeypatch.setattr(serve_module, "CONTENT_DIR", content)

    topic = serve_module.build_content_index()["technologies"][0]["topics"][0]

    assert topic["notesFile"] is None
    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is False


def test_aspnet_core_exposes_the_intro_and_part_one_in_chapter_order() -> None:
    index = serve_module.build_content_index()
    tech = next(tech for tech in index["technologies"] if tech["dir"] == "12_ASP.NET_Core")
    topics = tech["topics"][:7]

    assert tech["title"] == "ASP.NET Core"
    assert tech["hasTechnologyConcepts"] is True
    assert [topic["num"] for topic in topics] == list(range(1, 8))
    assert [topic["group"] for topic in topics] == ["Introduction"] + ["Part 1 · Minimal APIs"] * 6
    assert all(topic["notesFile"] == "notes.md" and topic["hasConcepts"] and topic["hasDrills"] for topic in topics)

    ungrouped = next(tech for tech in index["technologies"] if tech["dir"] == "10_AI_Engineering")
    assert all("group" not in topic for topic in ungrouped["topics"])


def test_spring_boot_exposes_parts_one_and_two_in_chapter_order() -> None:
    index = serve_module.build_content_index()
    tech = next(tech for tech in index["technologies"] if tech["dir"] == "13_Spring_Boot")
    topics = tech["topics"]

    assert tech["title"] == "Spring Boot"
    assert tech["hasTechnologyConcepts"] is True
    book_topics = [topic for topic in topics if 9 <= topic["num"] <= 21]

    assert [topic["num"] for topic in book_topics] == list(range(9, 22))
    assert [topic["group"] for topic in book_topics] == ["Part 1 · Basics"] * 2 + ["Part 2 · Building an application"] * 11
    assert all(topic["notesFile"] == "notes.md" and topic["hasConcepts"] and topic["hasDrills"] for topic in book_topics)


def test_spring_boot_lists_fundamentals_before_part_one() -> None:
    index = serve_module.build_content_index()
    tech = next(tech for tech in index["technologies"] if tech["dir"] == "13_Spring_Boot")
    topics = tech["topics"]

    assert [topic["num"] for topic in topics[:9]] == list(range(1, 10))
    assert [topic["group"] for topic in topics[:9]] == ["Part 0 · Spring fundamentals"] * 8 + ["Part 1 · Basics"]
    assert all(topic["hasConcepts"] and topic["hasDrills"] for topic in topics[:8])


DDIA_DIR = "14_Designing_Data_Intensive_Applications"
DDIA_TOPICS = (
    ("01_Trade_Offs_in_Data_Systems_Architecture", "Part 1 · Foundations of data systems"),
    ("02_Defining_Nonfunctional_Requirements", "Part 1 · Foundations of data systems"),
    ("03_Data_Models_and_Query_Languages", "Part 1 · Foundations of data systems"),
    ("04_Storage_and_Retrieval", "Part 1 · Foundations of data systems"),
    ("05_Encoding_and_Evolution", "Part 1 · Foundations of data systems"),
    ("06_Replication", "Part 2 · Distributed data"),
    ("07_Sharding", "Part 2 · Distributed data"),
    ("08_Transactions", "Part 2 · Distributed data"),
    ("09_The_Trouble_with_Distributed_Systems", "Part 2 · Distributed data"),
    ("10_Consistency_and_Consensus", "Part 2 · Distributed data"),
    ("11_Batch_Processing", "Part 3 · Derived data"),
    ("12_Stream_Processing", "Part 3 · Derived data"),
    ("13_A_Philosophy_of_Streaming_Systems", "Part 3 · Derived data"),
    ("14_Doing_the_Right_Thing", "Part 4 · Doing the right thing"),
)


def test_ddia_course_exposes_chapters_in_book_order_with_hyphenated_title() -> None:
    index = serve_module.build_content_index()
    tech = next(tech for tech in index["technologies"] if tech["dir"] == DDIA_DIR)
    topics = tech["topics"]

    assert tech["title"] == "Designing Data-Intensive Applications"
    assert tech["hasTechnologyConcepts"] is True
    assert [(topic["dir"], topic["group"]) for topic in topics] == list(DDIA_TOPICS)
    assert all(topic["notesFile"] == "notes.md" and topic["hasConcepts"] and topic["hasDrills"] for topic in topics)

    root = Path(__file__).resolve().parent.parent / "content" / DDIA_DIR
    for topic_dir, _ in DDIA_TOPICS:
        concepts = (root / topic_dir / "concepts.md").read_text(encoding="utf-8")
        drills = (root / topic_dir / "drills.md").read_text(encoding="utf-8")
        assert 10 <= len(concept_titles(concepts)) <= 19, topic_dir
        assert 6 <= drills.count("\n## ") <= 9, topic_dir
        for image in re.findall(r"!\[[^\]]*\]\(/content/([^)]+\.png)\)", concepts):
            assert (root.parent / image).is_file(), image

    other_titles = {tech["dir"]: tech["title"] for tech in index["technologies"] if tech["dir"] != DDIA_DIR}
    assert other_titles["09_System_Design_Interview"] == "System Design Interview"
    assert other_titles["12_ASP.NET_Core"] == "ASP.NET Core"


def test_ddia_cards_and_drills_link_to_real_cards() -> None:
    root = Path(__file__).resolve().parent.parent / "content"
    course = root / DDIA_DIR
    link = re.compile(r"\(#([^/)]+)/([^/)]+)(?:/concepts/([a-z0-9-]+))?\)")
    files = sorted(course.glob("*/*.md")) + [course / "technology_concepts.md"]
    assert files
    for path in files:
        for tech_dir, topic_dir, slug in link.findall(path.read_text(encoding="utf-8")):
            topic_path = root / tech_dir / topic_dir
            assert topic_path.is_dir(), f"{path.name}: missing topic {tech_dir}/{topic_dir}"
            if slug:
                titles = concept_titles((topic_path / "concepts.md").read_text(encoding="utf-8"))
                assert slug in {slugify(title) for title in titles}, f"{path}: missing card {topic_dir}/{slug}"


MICROSERVICES_DIR = "15_Building_Microservices"
MICROSERVICES_TOPICS = (
    ("01_What_Are_Microservices", "Part 1 · Foundation"),
    ("02_How_to_Model_Microservices", "Part 1 · Foundation"),
    ("03_Splitting_the_Monolith", "Part 1 · Foundation"),
    ("04_Microservice_Communication_Styles", "Part 1 · Foundation"),
    ("05_Implementing_Microservice_Communication", "Part 2 · Implementation"),
    ("06_Workflow", "Part 2 · Implementation"),
    ("07_Build", "Part 2 · Implementation"),
    ("08_Deployment", "Part 2 · Implementation"),
    ("09_Testing", "Part 2 · Implementation"),
    ("10_From_Monitoring_to_Observability", "Part 2 · Implementation"),
    ("11_Security", "Part 2 · Implementation"),
    ("12_Resiliency", "Part 2 · Implementation"),
    ("13_Scaling", "Part 2 · Implementation"),
    ("14_User_Interfaces", "Part 3 · People"),
    ("15_Organizational_Structures", "Part 3 · People"),
    ("16_The_Evolutionary_Architect", "Part 3 · People"),
    ("17_Bringing_It_All_Together", "Part 4 · Bringing it all together"),
)


def test_microservices_course_exposes_chapters_in_book_order() -> None:
    index = serve_module.build_content_index()
    tech = next(tech for tech in index["technologies"] if tech["dir"] == MICROSERVICES_DIR)
    topics = tech["topics"]

    assert tech["title"] == "Building Microservices"
    assert tech["hasTechnologyConcepts"] is True
    assert [(topic["dir"], topic["group"]) for topic in topics] == list(MICROSERVICES_TOPICS)
    assert all(topic["notesFile"] == "notes.md" and topic["hasConcepts"] and topic["hasDrills"] for topic in topics)

    root = Path(__file__).resolve().parent.parent / "content" / MICROSERVICES_DIR
    for topic in topics:
        concepts = (root / topic["dir"] / "concepts.md").read_text(encoding="utf-8")
        drills = (root / topic["dir"] / "drills.md").read_text(encoding="utf-8")
        assert 8 <= len(concept_titles(concepts)) <= 18, topic["dir"]
        assert 6 <= drills.count("\n## ") <= 9, topic["dir"]
        assert "![" not in drills, topic["dir"]
        images = re.findall(r"!\[[^\]]*\]\(/content/([^)]+\.png)\)", concepts)
        sources = re.findall(r"\]\(/content/([^)]+\.drawio)\)", concepts)
        assert len(images) == len(sources) == len(concept_titles(concepts)), f"{topic['dir']}: one diagram per card"
        for path in images + sources:
            assert (root.parent / path).is_file(), path


def test_microservices_cards_and_drills_link_to_real_cards() -> None:
    root = Path(__file__).resolve().parent.parent / "content"
    course = root / MICROSERVICES_DIR
    link = re.compile(r"\(#([^/)]+)/([^/)]+)(?:/concepts/([a-z0-9-]+))?\)")
    files = sorted(course.glob("*/*.md")) + [course / "technology_concepts.md"]
    assert files
    for path in files:
        for tech_dir, topic_dir, slug in link.findall(path.read_text(encoding="utf-8")):
            topic_path = root / tech_dir / topic_dir
            assert topic_path.is_dir(), f"{path.name}: missing topic {tech_dir}/{topic_dir}"
            if slug:
                titles = concept_titles((topic_path / "concepts.md").read_text(encoding="utf-8"))
                assert slug in {slugify(title) for title in titles}, f"{path}: missing card {topic_dir}/{slug}"


HARNESS_DIR = "16_Agent_Harness_and_Evals"
HARNESS_GROUPS = {
    "Part 1 · A measured harness": [1, 2, 3],
    "Part 2 · Durable and safe execution": [4, 5, 6, 7],
    "Part 3 · Evals": [8, 9, 10],
    "Part 4 · Scale, release and improve": [11, 12, 13],
}
# Topics written so far; each new topic appends its entry here.
HARNESS_TOPICS: tuple[tuple[str, str], ...] = (
    ("01_Harness_Architecture_and_Task_Contracts", "Part 1 · A measured harness"),
    ("02_Agent_Loop_and_Tool_Contracts", "Part 1 · A measured harness"),
    ("03_Instrumentation_and_Trace_Design", "Part 1 · A measured harness"),
)


def test_agent_harness_course_exposes_written_topics_with_override_title() -> None:
    index = serve_module.build_content_index()
    tech = next(tech for tech in index["technologies"] if tech["dir"] == HARNESS_DIR)
    topics = tech["topics"]

    assert tech["title"] == "Agent Harnesses, Evals and Observability"
    assert tech["hasTechnologyConcepts"] is True
    root = Path(__file__).resolve().parent.parent / "content" / HARNESS_DIR
    assert json.loads((root / "topic_groups.json").read_text(encoding="utf-8")) == HARNESS_GROUPS
    assert [(topic["dir"], topic["group"]) for topic in topics] == list(HARNESS_TOPICS)
    assert all(topic["notesFile"] == "notes.md" and topic["hasConcepts"] and topic["hasDrills"] for topic in topics)

    for topic in topics:
        concepts = (root / topic["dir"] / "concepts.md").read_text(encoding="utf-8")
        drills = (root / topic["dir"] / "drills.md").read_text(encoding="utf-8")
        assert 12 <= len(concept_titles(concepts)) <= 20, topic["dir"]
        assert 6 <= drills.count("\n## ") <= 9, topic["dir"]
        assert "![" not in drills, topic["dir"]
        # One diagram (.png plus .drawio) per card is asserted in the diagrams phase, as for course 15.
        for image in re.findall(r"!\[[^\]]*\]\(/content/([^)]+\.png)\)", concepts):
            assert (root.parent / image).is_file(), image


def test_agent_harness_cards_and_drills_link_to_real_cards() -> None:
    root = Path(__file__).resolve().parent.parent / "content"
    course = root / HARNESS_DIR
    link = re.compile(r"\(#([^/)]+)/([^/)]+)(?:/concepts/([a-z0-9-]+))?\)")
    files = sorted(course.glob("*/*.md")) + [course / "technology_concepts.md"]
    assert files
    for path in files:
        for tech_dir, topic_dir, slug in link.findall(path.read_text(encoding="utf-8")):
            topic_path = root / tech_dir / topic_dir
            assert topic_path.is_dir(), f"{path.name}: missing topic {tech_dir}/{topic_dir}"
            if slug:
                titles = concept_titles((topic_path / "concepts.md").read_text(encoding="utf-8"))
                assert slug in {slugify(title) for title in titles}, f"{path}: missing card {topic_dir}/{slug}"


def test_aspnet_core_exposes_part_three_in_chapter_order() -> None:
    index = serve_module.build_content_index()
    tech = next(tech for tech in index["technologies"] if tech["dir"] == "12_ASP.NET_Core")
    topics = [topic for topic in tech["topics"] if 13 <= topic["num"] <= 22]

    assert [topic["num"] for topic in topics] == list(range(13, 23))
    assert all(topic["group"] == "Part 3 · Razor Pages and MVC" for topic in topics)
    assert all(topic["notesFile"] == "notes.md" and topic["hasConcepts"] and topic["hasDrills"] for topic in topics)


def test_aspnet_core_exposes_part_four_in_chapter_order() -> None:
    index = serve_module.build_content_index()
    tech = next(tech for tech in index["technologies"] if tech["dir"] == "12_ASP.NET_Core")
    topics = [topic for topic in tech["topics"] if 23 <= topic["num"] <= 29]

    assert [topic["num"] for topic in topics] == list(range(23, 30))
    assert all(topic["group"] == "Part 4 · Security and deployment" for topic in topics)
    assert all(topic["notesFile"] == "notes.md" and topic["hasConcepts"] and topic["hasDrills"] for topic in topics)


def test_aspnet_core_exposes_part_five_and_beyond_in_chapter_order() -> None:
    index = serve_module.build_content_index()
    tech = next(tech for tech in index["technologies"] if tech["dir"] == "12_ASP.NET_Core")
    topics = [topic for topic in tech["topics"] if 30 <= topic["num"] <= 37]

    assert [topic["num"] for topic in topics] == list(range(30, 38))
    assert all(topic["group"] == "Part 5 · Advanced ASP.NET Core" for topic in topics[:7])
    assert topics[7]["group"] == "Beyond the book"
    assert all(topic["notesFile"] == "notes.md" and topic["hasConcepts"] and topic["hasDrills"] for topic in topics)


def test_algorithmic_complexity_topic_exposes_drills() -> None:
    index = serve_module.build_content_index()
    topic = next(
        item
        for tech in index["technologies"]
        if tech["dir"] == "07_Data_Structures_and_Algorithms"
        for item in tech["topics"]
        if item["dir"] == "01_Algorithmic_Complexity"
    )

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"


def test_interview_framework_topic_exposes_drills() -> None:
    index = serve_module.build_content_index()
    topic = next(
        item
        for tech in index["technologies"]
        if tech["dir"] == "09_System_Design_Interview"
        for item in tech["topics"]
        if item["dir"] == "01_Interview_Framework_and_Process"
    )

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = (
        Path(__file__).resolve().parent.parent
        / "content"
        / "09_System_Design_Interview"
        / "01_Interview_Framework_and_Process"
    )
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## The Four-Step Framework",
        "## Time Allocation",
        "## Back-of-the-Envelope Estimation",
        "## QPS and Storage Estimate",
        "## Choosing the Deep-Dive Focus",
        "## The Wrap-Up Checklist",
    ):
        assert heading in concepts
    assert "Understand & establish scope" in concepts
    assert "Propose high-level design & get buy-in" in concepts
    assert "Design deep dive" in concepts
    assert "2^10" in concepts
    assert "99.999%" in concepts
    assert drills.count("**Answer:**") >= 6
    assert "estimate_load" in notes


def test_scalability_fundamentals_topic_exposes_drills() -> None:
    index = serve_module.build_content_index()
    topic = next(
        item
        for tech in index["technologies"]
        if tech["dir"] == "09_System_Design_Interview"
        for item in tech["topics"]
        if item["dir"] == "02_Scalability_Fundamentals"
    )

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = (
        Path(__file__).resolve().parent.parent / "content" / "09_System_Design_Interview" / "02_Scalability_Fundamentals"
    )
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Vertical Scaling",
        "## Horizontal Scaling",
        "## Stateless vs. Stateful Services",
        "## Shared Session Store",
        "## Describing Load",
        "## Describing Performance",
        "## The Scale Cube",
        "## Scaling from Zero to Millions",
    ):
        assert heading in concepts
    assert "Multiple data centers" in concepts
    assert "Logging, metrics, automation" in concepts
    assert "The design lives in Observability" in concepts
    assert "no observability topic yet" not in concepts.lower()
    assert "shared session store" in concepts.lower()
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "feed_plan" in notes
    assert "Shared session store" in notes
    assert "25_Observability" in notes


def test_high_availability_topic_exposes_drills() -> None:
    index = serve_module.build_content_index()
    topic = next(
        item
        for tech in index["technologies"]
        if tech["dir"] == "09_System_Design_Interview"
        for item in tech["topics"]
        if item["dir"] == "03_High_Availability_and_Reliability"
    )

    assert topic["title"] == "High Availability and Reliability"
    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = (
        Path(__file__).resolve().parent.parent
        / "content"
        / "09_System_Design_Interview"
        / "03_High_Availability_and_Reliability"
    )
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Availability and the Nines",
        "## MTBF and MTTR",
        "## Redundancy and Replication",
        "## Failover Strategies",
        "## Active-Active vs. Active-Passive",
        "## Multi-DC and Geo Routing",
        "## SLA, SLO, and SLI",
        "## Graceful Degradation",
        "## Circuit Breaker Pattern",
    ):
        assert heading in concepts
    assert concepts.count("## Multi-DC and Geo Routing") == 1
    assert "Residency" in concepts
    assert "Fail closed" in concepts
    assert "commit_ms" in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "still_east" in drills
    assert "998001" in drills
    assert "3153" in drills
    assert "local-copy" in notes
    assert "02_Scalability_Fundamentals" in notes
    assert "25_Observability" in notes
    assert "22_Content_Distribution_and_Media" in notes


def test_load_balancing_topic_exposes_drills() -> None:
    index = serve_module.build_content_index()
    topic = next(
        item
        for tech in index["technologies"]
        if tech["dir"] == "09_System_Design_Interview"
        for item in tech["topics"]
        if item["dir"] == "04_Load_Balancing"
    )

    assert topic["title"] == "Load Balancing"
    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "09_System_Design_Interview" / "04_Load_Balancing"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## What a Load Balancer Does",
        "## In Front of the Web Tier",
        "## DNS-Level Load Balancing",
        "## Layer 4 vs. Layer 7 Load Balancing",
        "## TLS Termination",
        "## Load Balancing Algorithms",
        "## Health Checks",
        "## Sticky Sessions (Session Affinity)",
        "## Load Balancer as a Single Point of Failure",
    ):
        assert heading in concepts
    assert "Shared Session Store" in concepts
    assert "02_Scalability_Fundamentals" in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "333 500" in drills
    assert "vip-moved" in drills
    assert "pick_door" in notes
    assert "web-b web-c" in notes
    assert "02_Scalability_Fundamentals" in notes
    assert "03_High_Availability_and_Reliability" in notes
    assert "10_Networking_and_Communication" in notes


def test_scalability_multi_dc_pointer_names_the_card() -> None:
    topic_dir = (
        Path(__file__).resolve().parent.parent / "content" / "09_System_Design_Interview" / "02_Scalability_Fundamentals"
    )
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    assert "There is no dedicated multi-data-center card yet." not in notes
    assert "Multi-DC and Geo Routing" in notes
    assert "no dedicated multi-data-center card" not in drills
    assert "Multi-DC and Geo Routing card in High Availability" in drills


def test_observability_topic_exposes_drills() -> None:
    index = serve_module.build_content_index()
    topic = next(
        item
        for tech in index["technologies"]
        if tech["dir"] == "09_System_Design_Interview"
        for item in tech["topics"]
        if item["dir"] == "25_Observability"
    )

    assert topic["title"] == "Observability"
    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "09_System_Design_Interview" / "25_Observability"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Per-Server Logs",
        "## Centralized Logs",
        "## Error Logs",
        "## Host Metrics",
        "## Tier Metrics",
        "## Business Metrics",
        "## Continuous Integration",
        "## Repeatable Deploys",
        "## Fleet Growth",
    ):
        assert heading in concepts
    assert "request id" in concepts.lower()
    assert "data center" in concepts.lower()
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "31600" in drills
    assert "tier_error_rate" in notes
    assert "01_Interview_Framework_and_Process" in notes
    assert "02_Scalability_Fundamentals" in notes
    assert "03_High_Availability_and_Reliability" in notes


def test_caching_topic_has_no_cdn_card() -> None:
    index = serve_module.build_content_index()
    topic = next(
        item
        for tech in index["technologies"]
        if tech["dir"] == "09_System_Design_Interview"
        for item in tech["topics"]
        if item["dir"] == "05_Caching"
    )

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "09_System_Design_Interview" / "05_Caching"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## When Caching Helps",
        "## Cache Tier Placement",
        "## Hit Ratio Math",
        "## Cache-Aside (Lazy Loading)",
        "## Read-Through and Write-Through",
        "## Write-Behind (Write-Back)",
        "## Eviction Policies",
        "## TTL Tuning",
        "## Cache Invalidation",
        "## Cache Stampede Protection",
        "## Hot Key Mitigation",
        "## Distributed Cache Architecture",
        "## Cache Failure and Overprovisioning",
        "## Multi-Layer Caching",
    ):
        assert heading in concepts
    for heading in (
        "## Hit Ratio Latency",
        "## Required Hit Ratio",
        "## Stale Read Race",
        "## LRU Trace",
        "## Pick the Write Pattern",
        "## Stampede Fix",
        "## Cache Node Loss",
        "## Hot Key Split",
    ):
        assert heading in drills
    assert len(concepts.split("\n## ")) == 14
    cards = drills.split("\n## ")[1:]
    assert len(cards) == 8
    answer_bodies = [card.split("**Answer:**", 1)[1] for card in cards]
    assert sum("```python" in body for body in answer_bodies) == 7
    assert "```python" not in answer_bodies[4]
    assert "0.8 5 100" in drills
    assert "0.95 20" in drills
    assert "no-second-delete" in drills
    assert "('B', ['C', 'A', 'D'])" in drills
    assert "30 1" in drills
    assert "200 650" in drills
    assert "850 250" in drills
    assert "write_then_delete" in notes
    assert "None 2.4 100 67" in notes
    assert "80–95" not in concepts
    assert "80–95" not in notes
    assert "80-95" not in concepts
    assert "80-95" not in notes
    assert "two sources of truth" not in notes.lower()
    assert "source of truth" in concepts.lower()
    assert "## CDN" not in concepts
    assert "## CDN" not in drills
    assert "Content Delivery Network" not in concepts
    assert "Content Delivery Network" not in drills
    assert "Content Delivery Network" not in notes
    assert "pull" not in notes.lower()
    assert "22_Content_Distribution_and_Media" in notes
    assert "08_Data_Partitioning_and_Consistent_Hashing" in notes
    assert "09_Consistency_and_Replication" in notes


def test_relational_databases_topic_exposes_drills() -> None:
    index = serve_module.build_content_index()
    topic = next(
        item
        for tech in index["technologies"]
        if tech["dir"] == "09_System_Design_Interview"
        for item in tech["topics"]
        if item["dir"] == "06_Databases_Relational"
    )

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "09_System_Design_Interview" / "06_Databases_Relational"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    concept_headings = [
        "## Relational Database",
        "## Choosing Relational or NoSQL",
        "## ACID Properties",
        "## Normalization and Denormalization",
        "## Indexing",
        "## Vertical Database Scaling",
        "## Database Replication",
        "## Read Replicas",
        "## Failover and Promotion",
        "## Database Sharding",
        "## Sharding Challenges",
    ]
    drill_headings = [
        "## Replica Count",
        "## Read After Write",
        "## Primary Loss",
        "## Vertical or Shard",
        "## Shard Key Pick",
        "## Hot Shard",
        "## Resharding Cost",
        "## Index Choice",
    ]
    for heading in concept_headings:
        assert heading in concepts
    for heading in drill_headings:
        assert heading in drills
    assert concept_titles(concepts) == [heading.removeprefix("## ") for heading in concept_headings]
    assert concept_titles(drills) == [heading.removeprefix("## ") for heading in drill_headings]
    assert len(concepts.split("\n## ")) == 11
    cards = drills.split("\n## ")[1:]
    assert len(cards) == 8
    answer_bodies = {card.split("\n", 1)[0]: card.split("**Answer:**", 1)[1] for card in cards}
    assert sum("```python" in body for body in answer_bodies.values()) == 6
    assert "```python" not in answer_bodies["Vertical or Shard"]
    assert "```python" not in answer_bodies["Index Choice"]
    assert "12000 8000 True False True" in drills
    assert "False True True True" in drills
    assert "[75, 76, 77, 78, 79, 80] [] [72, 73, 74, 75, 76, 77, 78, 79, 80]" in drills
    assert "1 2 4 8" in drills
    assert "7750 750" in drills
    assert "800 50" in drills
    assert "6 12000 8000" in notes
    assert "Normalization vs. Denormalization" not in concepts
    assert "W + R > N" not in concepts
    assert "W + R > N" not in notes
    assert "W + R > N" not in drills
    assert "zero data loss" not in concepts.lower()
    assert "instant failover" not in concepts.lower()
    assert "07_Databases_NoSQL_and_Specialized" in notes
    assert "08_Data_Partitioning_and_Consistent_Hashing" in notes
    assert "09_Consistency_and_Replication" in notes
    assert "05_Caching" in notes
    assert "03_High_Availability_and_Reliability" in concepts
    assert "02_Scalability_Fundamentals" in concepts


def test_content_distribution_owns_cdn_and_drills() -> None:
    index = serve_module.build_content_index()
    topic = next(
        item
        for tech in index["technologies"]
        if tech["dir"] == "09_System_Design_Interview"
        for item in tech["topics"]
        if item["dir"] == "22_Content_Distribution_and_Media"
    )

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = (
        Path(__file__).resolve().parent.parent / "content" / "09_System_Design_Interview" / "22_Content_Distribution_and_Media"
    )
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Why a CDN",
        "## Edge and Origin",
        "## Cacheable and Dynamic",
        "## CDN TTL",
        "## Purge and Invalidation",
        "## PoPs and Placement",
        "## Origin Shield",
        "## Video Uploading and Transcoding",
        "## Adaptive Bitrate Streaming",
        "## CDN Cost Optimization",
        "## File Sync and Conflict Resolution",
        "## Image Processing and Optimization",
    ):
        assert heading in concepts
    assert concepts.count("A CDN is a set of caches") == 1
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 6
    assert all("```python" in answer for answer in answers)
    assert "origin_fetches_per_sec" in drills
    assert "hit_ratio" in drills
    assert "05_Caching" in notes
    assert "origin shield" in notes.lower()


def test_scalability_cdn_pointer_targets_content_distribution() -> None:
    topic_dir = (
        Path(__file__).resolve().parent.parent / "content" / "09_System_Design_Interview" / "02_Scalability_Fundamentals"
    )
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    assert "Foundational CDN behavior stays in Caching" not in concepts
    assert "Foundational CDN and media pipelines both live in Content Distribution." in concepts
    assert "Basic CDN stays in Caching" not in notes
    assert "22_Content_Distribution_and_Media" in notes
    assert '"CDN basics": "Content Distribution"' in drills
    assert '"CDN basics": "Caching"' not in drills


CODING_PROBLEMS_TOPICS = (
    "01_Math_and_Logic_Puzzles",
    "02_Object-Oriented_Design",
    "03_Testing",
    "04_Databases_and_SQL",
    "05_Threads_and_Locks",
    "06_Moderate_Problems",
    "07_Hard_Problems",
    "08_Approaching_a_Coding_Problem",
    "09_Two_Pointers",
    "10_Hash_Maps_and_Sets",
    "11_Linked_Lists",
    "12_Fast_and_Slow_Pointers",
    "13_Sliding_Windows",
    "14_Binary_Search",
    "15_Stacks",
    "16_Heaps",
    "17_Intervals",
    "18_Prefix_Sums",
    "19_Trees",
    "20_Tries",
    "21_Graphs",
    "22_Backtracking",
    "23_Dynamic_Programming",
    "24_Greedy",
    "25_Sort_and_Search",
    "26_Bit_Manipulation",
    "27_Math_and_Geometry",
)


def _coding_problems_tech() -> dict:
    index = serve_module.build_content_index()
    return next(tech for tech in index["technologies"] if tech["dir"] == "11_Coding_Problems")


def test_coding_problems_section_is_indexed_in_order() -> None:
    tech = _coding_problems_tech()

    assert tech["num"] == 11
    assert tech["title"] == "Coding Problems"
    assert tech["hasTechnologyConcepts"] is False
    assert [topic["dir"] for topic in tech["topics"]] == list(CODING_PROBLEMS_TOPICS)
    assert [topic["title"] for topic in tech["topics"]] == [
        "Math and Logic Puzzles",
        "Object-Oriented Design",
        "Testing",
        "Databases and SQL",
        "Threads and Locks",
        "Moderate Problems",
        "Hard Problems",
        "Approaching a Coding Problem",
        "Two Pointers",
        "Hash Maps and Sets",
        "Linked Lists",
        "Fast and Slow Pointers",
        "Sliding Windows",
        "Binary Search",
        "Stacks",
        "Heaps",
        "Intervals",
        "Prefix Sums",
        "Trees",
        "Tries",
        "Graphs",
        "Backtracking",
        "Dynamic Programming",
        "Greedy",
        "Sort and Search",
        "Bit Manipulation",
        "Math and Geometry",
    ]


def test_math_and_logic_puzzles_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "01_Math_and_Logic_Puzzles")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "01_Math_and_Logic_Puzzles"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Divisibility",
        "## Checking for primality",
        "## Sieve of Eratosthenes",
        "## Probability of A and B",
        "## Probability of A or B",
        "## Independence",
        "## Mutual exclusivity",
        "## Start talking",
        "## Develop rules and patterns",
        "## Worst case shifting",
        "## Algorithm approaches",
        "## GCD and LCM",
        "## Modular arithmetic",
        "## Fast exponentiation",
        "## Overflow awareness",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 12
    assert all("```python" in answer for answer in answers)
    assert "math.isqrt" in concepts
    assert "mod_pow" in notes


def test_object_oriented_design_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "02_Object-Oriented_Design")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "02_Object-Oriented_Design"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Handle ambiguity",
        "## Define the core objects",
        "## Analyze relationships",
        "## Investigate actions",
        "## Encapsulation",
        "## Inheritance",
        "## Polymorphism",
        "## Composition over inheritance",
        "## Interfaces vs abstract classes",
        "## SOLID",
        "## Singleton",
        "## Factory method",
        "## Strategy",
        "## Observer",
        "## Decorator and Adapter",
        "## State machines",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 12
    assert all("```python" in answer for answer in answers)
    assert "FeePolicy" in concepts or "price" in concepts
    assert "BikeCage" in notes


def test_testing_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "03_Testing")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "03_Testing"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## What the interviewer is looking for",
        "## Testing a real-world object",
        "## Manual vs automated",
        "## Black-box vs white-box",
        "## Testing a function",
        "## Unit, integration, and end-to-end",
        "## The test pyramid",
        "## Equivalence classes",
        "## Boundary values",
        "## Edge and error cases",
        "## Stubs, fakes, and mocks",
        "## Property-based testing",
        "## Flaky tests and determinism",
        "## Load and security basics",
        "## Troubleshooting questions",
        "## A troubleshooting sequence",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 12
    assert all("```python" in answer for answer in answers)
    assert "locker_fee" in notes


def test_databases_and_sql_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "04_Databases_and_SQL")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "04_Databases_and_SQL"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Explicit and implicit joins",
        "## Inner, left, and full joins",
        "## Self joins and anti-joins",
        "## SELECT, INSERT, UPDATE, DELETE",
        "## WHERE, GROUP BY, and HAVING",
        "## NULL",
        "## Subqueries and CTEs",
        "## Window functions",
        "## First through third normal form",
        "## Keys and constraints",
        "## Indexes",
        "## Transactions, ACID, and isolation",
        "## When to denormalize",
        "## Handle ambiguity",
        "## Core tables, relationships, and actions",
        "## Large database design",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 12
    assert all("```sql" in answer for answer in answers)
    assert "potters" in notes


def test_threads_and_locks_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "05_Threads_and_Locks")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "05_Threads_and_Locks"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Threads and processes",
        "## Threads in Java",
        "## Race conditions",
        "## Locks and synchronized blocks",
        "## Mutex, semaphore, and monitor",
        "## Wait, notify, and condition variables",
        "## Producer and consumer",
        "## Reader-writer locks",
        "## Atomics and compare-and-swap",
        "## Thread pools",
        "## The Coffman conditions",
        "## Lock ordering",
        "## Livelock and starvation",
        "## Visibility and happens-before",
        "## The GIL, briefly",
        "## What you say first",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 12
    assert all("```python" in answer for answer in answers)
    assert "GIL" in notes


def test_moderate_problems_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "06_Moderate_Problems")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "06_Moderate_Problems"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## One insight and its cost",
        "## Bit tests and masks",
        "## Swap without a temporary",
        "## Overflow-safe arithmetic",
        "## Count with a map",
        "## Two pointers",
        "## Sliding window",
        "## Prefix sums",
        "## Sort, then scan",
        "## Merge intervals",
        "## Simulate a small machine",
        "## Digits, not the whole number",
        "## Modulo and gcd",
        "## Estimate, then the edges",
        "## Check the fast path",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 12
    assert all("```python" in answer for answer in answers)
    assert "smallest_gap" in notes


def test_hard_problems_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "07_Hard_Problems")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "07_Hard_Problems"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Optimize brute force in steps",
        "## Bit-level arithmetic",
        "## A fair shuffle",
        "## Reservoir sampling",
        "## A heap for top-k",
        "## Two heaps for a running median",
        "## A trie for many patterns",
        "## Union-find",
        "## A monotonic stack",
        "## DP on strings",
        "## Divide and conquer",
        "## Search on a one-change graph",
        "## Majority vote",
        "## Counting and buckets",
        "## A candidate is not an answer",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 12
    assert all("```python" in answer for answer in answers)
    assert "coldest" in notes


def test_two_pointers_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "09_Two_Pointers")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Two Pointers"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "09_Two_Pointers"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Two indexes",
        "## Pair sum in a sorted array",
        "## Shift zeros to the end",
        "## Next permutation",
        "## Zero-sum triplets",
        "## Palindrome skipping punctuation",
        "## Largest container",
        "## Two pointers, a hash map, or brute force",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "pair_sum_sorted" in notes


def test_hash_maps_and_sets_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "10_Hash_Maps_and_Sets")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Hash Maps and Sets"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "10_Hash_Maps_and_Sets"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Lookup by a key",
        "## Pair sum in an unsorted array",
        "## A second pass for arrival order",
        "## A grouping key",
        "## A valid digit grid",
        "## Zero a row and a column",
        "## Longest consecutive run",
        "## Triplets at a fixed ratio",
        "## A hash map, an array, a sort, or two pointers",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "pair_sum_unsorted" in notes


def test_linked_lists_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "11_Linked_Lists")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Linked Lists"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "11_Linked_Lists"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Pointer rewiring",
        "## Dummy head",
        "## Reverse a linked list",
        "## Remove the kth last node",
        "## Intersection of two lists",
        "## Least recently used cache",
        "## Palindrome linked list",
        "## Flatten child lists",
        "## Rewire, copy, gap, or map",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "reverse_iter" in notes


def test_fast_and_slow_pointers_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "12_Fast_and_Slow_Pointers")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Fast and Slow Pointers"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "12_Fast_and_Slow_Pointers"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Fast and slow pointers",
        "## Meeting on a cycle",
        "## Detect a cycle",
        "## Find the start of a cycle",
        "## Middle of a linked list",
        "## Duplicate in 1 through n",
        "## Happy number",
        "## Two speeds or a set",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "cycle_start" in notes


def test_sliding_windows_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "13_Sliding_Windows")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Sliding Windows"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "13_Sliding_Windows"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Sliding window",
        "## Fixed-size window",
        "## Longest window under a budget",
        "## Shortest window to a target",
        "## Window state",
        "## Longest substring without repeats",
        "## Repeating character replacement",
        "## When a shrink is not legal",
        "## Window, two pointers, or prefix sums",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "count_anagram_windows" in notes


def test_binary_search_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "14_Binary_Search")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Binary Search"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "14_Binary_Search"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Binary search",
        "## Exact match in a sorted array",
        "## Lower and upper bound",
        "## First and last index of a value",
        "## Smallest value that passes a monotone test",
        "## Largest cut height that still yields enough",
        "## Search a rotated sorted array",
        "## Median of two sorted arrays",
        "## Search a row-major matrix",
        "## Any index greater than its neighbors",
        "## Random pick by weight",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "highest_blade" in notes


def test_stacks_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "15_Stacks")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Stacks"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "15_Stacks"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## When a stack fits",
        "## Matching nested structures",
        "## Monotonic stack\n",
        "## Monotonic stack cost",
        "## Valid parentheses",
        "## Basic calculator",
        "## Remove adjacent duplicates",
        "## Queue from two stacks",
        "## Sliding window maximum",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "next_greater" in notes


def test_heaps_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "16_Heaps")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Heaps"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "16_Heaps"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## When the next value comes from a heap",
        "## The survivor you would drop",
        "## Heapify the counts, then pop k",
        "## One sorted list from k sorted lists",
        "## The size fix after a direct push",
        "## The next value is in the next k + 1",
        "## Heap, sort, quickselect, or buckets",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "top_k_words" in notes


def test_intervals_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "17_Intervals")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Intervals"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "17_Intervals"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Closed and half-open intervals",
        "## Intersection of two intervals",
        "## Insert an interval",
        "## Overlaps between two lists",
        "## Count overlapping intervals",
        "## Minimum intervals to remove",
        "## Minimum arrows",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "peak_overlap" in notes


def test_prefix_sums_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "18_Prefix_Sums")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Prefix Sums"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "18_Prefix_Sums"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Prefix sum array",
        "## Range sum queries",
        "## Count subarrays that sum to k",
        "## Longest subarray that sums to k",
        "## Product of array except self",
        "## Prefix remainders",
        "## 2D prefix sums",
        "## Difference arrays",
        "## Weighted random pick",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "count_sum_k" in notes


def test_trees_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "19_Trees")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Trees"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "19_Trees"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Return up or carry down",
        "## Level-order with the level-size loop",
        "## Balanced tree check",
        "## Widest level",
        "## Validate a BST",
        "## Lowest common ancestor",
        "## Rebuild a tree from traversals",
        "## Maximum path sum",
        "## Vertical columns",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "level_order" in notes


def test_tries_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "20_Tries")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Tries"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "20_Tries"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Node design",
        "## Design a trie",
        "## Store answers in the nodes",
        "## Wildcard search",
        "## Find all words on a board",
        "## Remove found words and dead branches",
        "## Binary trie for maximum XOR",
        "## Compressed tries",
        "## Trie, set, or sorted list",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "TrieNode" in notes


def test_graphs_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "21_Graphs")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Graphs"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "21_Graphs"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Building an adjacency list",
        "## Clone a graph",
        "## Count islands",
        "## Spread from many sources",
        "## Two-colour check",
        "## Word ladder with bidirectional BFS",
        "## Union-find for merging groups",
        "## Prerequisites and topological order",
        "## Dijkstra for weighted distances",
        "## Minimum spanning tree",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "bfs_steps" in notes


def test_backtracking_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "22_Backtracking")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Backtracking"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "22_Backtracking"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## The state space tree",
        "## Choose, explore, undo",
        "## Permutations, subsets, and combinations",
        "## Pruning and constraint bookkeeping",
        "## All permutations",
        "## All subsets",
        "## Placing n queens",
        "## Combinations that reach a target",
        "## Phone keypad letter strings",
        "## Repeated values: sort and skip",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "topping_groups" in notes


def test_dynamic_programming_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "23_Dynamic_Programming")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Dynamic Programming"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "23_Dynamic_Programming"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## State, recurrence, and base cases",
        "## Top-down and bottom-up",
        "## Keeping only the rows you read",
        "## Climbing stairs",
        "## Fewest coins for a target",
        "## Counting grid paths",
        "## Longest common subsequence",
        "## Longest palindromic substring",
        "## Maximum subarray sum",
        "## 0/1 knapsack",
        "## Largest square of ones",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "fewest_tickets" in notes


def test_greedy_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "24_Greedy")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Greedy"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "24_Greedy"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Spotting a greedy problem",
        "## Greedy choice and optimal substructure",
        "## The exchange argument",
        "## The stays-ahead argument",
        "## Fractional and 0/1 knapsack",
        "## Greedy or dynamic programming",
        "## Merging the cheapest pair first",
        "## Jump to the end",
        "## Gas stations around a loop",
        "## Candies by rating",
        "## Greedy in an interview",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "fewest_taps" in notes


def test_sort_and_search_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "25_Sort_and_Search")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Sort and Search"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "25_Sort_and_Search"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Sorting as a first step",
        "## Picking a sort by the constraints",
        "## Merging two sorted runs",
        "## Sort a linked list",
        "## Partitioning around a pivot",
        "## Pivot choice and the worst case",
        "## Sort an array with quicksort",
        "## Counting sort for small ranges",
        "## Kth largest with a heap",
        "## Quickselect",
        "## Three values in one pass",
        "## Sort, heap, or select",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "k_closest" in notes


def test_bit_manipulation_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "26_Bit_Manipulation")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Bit Manipulation"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "26_Bit_Manipulation"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Spotting a bit manipulation problem",
        "## The six operators",
        "## Masks: test, set, clear, toggle",
        "## The lowest set bit",
        "## XOR cancellation",
        "## Fixed width in Python",
        "## Bitmasks as small sets",
        "## Counting set bits",
        "## Building answers from smaller numbers",
        "## Set-bit counts from 0 to n",
        "## The one unpaired value",
        "## Swap odd and even bits",
        "## Bits or another tool",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "best_disjoint_pair" in notes


def test_math_and_geometry_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "27_Math_and_Geometry")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Math and Geometry"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "27_Math_and_Geometry"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Spotting a math and geometry problem",
        "## Floats and exact answers",
        "## Overflow checks before the operation",
        "## Digits with truncating division",
        "## Reduced fractions as keys",
        "## Modular answers for huge counts",
        "## Walking shrinking boundaries",
        "## Patterns from small cases",
        "## Recurrences that shrink the problem",
        "## Spiral order of a matrix",
        "## Reverse a 32-bit integer",
        "## Most points on one line",
        "## The last survivor in a circle",
        "## First even number in a sum triangle",
        "## Formula, simulation, or search",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "fence_posts" in notes


def test_approaching_a_coding_problem_topic_exposes_drills() -> None:
    tech = _coding_problems_tech()
    topic = next(item for item in tech["topics"] if item["dir"] == "08_Approaching_a_Coding_Problem")

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"
    assert topic["title"] == "Approaching a Coding Problem"

    topic_dir = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems" / "08_Approaching_a_Coding_Problem"
    concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
    drills = (topic_dir / "drills.md").read_text(encoding="utf-8")
    notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
    for heading in (
        "## Coding interview formats",
        "## What interviewers score",
        "## The six-step answer",
        "## Clarifying questions that change the algorithm",
        "## Constraints set the target complexity",
        "## Brute force, then name the waste",
        "## Restate the complexity after coding",
        "## Ask before built-ins and in-place changes",
        "## Testing out loud",
        "## Talking through the problem",
        "## Getting unstuck",
        "## The pattern recognition map",
        "## When two patterns fit",
        "## Practising pattern recognition",
    ):
        assert heading in concepts
    answers = drills.split("**Answer:**")[1:]
    assert len(answers) >= 8
    assert all("```python" in answer for answer in answers)
    assert "plan_for" in notes


def test_coding_problems_scaffolds_render_without_drills() -> None:
    tech = _coding_problems_tech()
    root = Path(__file__).resolve().parent.parent / "content" / "11_Coding_Problems"
    finished = {
        "01_Math_and_Logic_Puzzles",
        "02_Object-Oriented_Design",
        "03_Testing",
        "04_Databases_and_SQL",
        "05_Threads_and_Locks",
        "06_Moderate_Problems",
        "07_Hard_Problems",
        "08_Approaching_a_Coding_Problem",
        "09_Two_Pointers",
        "10_Hash_Maps_and_Sets",
        "11_Linked_Lists",
        "12_Fast_and_Slow_Pointers",
        "13_Sliding_Windows",
        "14_Binary_Search",
        "15_Stacks",
        "16_Heaps",
        "17_Intervals",
        "18_Prefix_Sums",
        "19_Trees",
        "20_Tries",
        "21_Graphs",
        "22_Backtracking",
        "23_Dynamic_Programming",
        "24_Greedy",
        "25_Sort_and_Search",
        "26_Bit_Manipulation",
        "27_Math_and_Geometry",
    }
    scaffolds = [item for item in tech["topics"] if item["dir"] not in finished]

    assert scaffolds == []
    assert [item["dir"] for item in scaffolds] == list(CODING_PROBLEMS_TOPICS[27:])
    for topic in scaffolds:
        assert topic["hasDrills"] is False
        assert topic["hasConcepts"] is True
        assert topic["notesFile"] == "notes.md"
        topic_dir = root / topic["dir"]
        assert not (topic_dir / "drills.md").exists()
        concepts = (topic_dir / "concepts.md").read_text(encoding="utf-8")
        notes = (topic_dir / "notes.md").read_text(encoding="utf-8")
        assert concepts.startswith("## ")
        assert concepts.count("\n## ") >= 5
        assert notes.startswith("# ")
        assert "## Key Points" in notes
        assert "## Example" in notes


def test_arrays_strings_hash_tables_topic_exposes_drills() -> None:
    index = serve_module.build_content_index()
    topic = next(
        item
        for tech in index["technologies"]
        if tech["dir"] == "07_Data_Structures_and_Algorithms"
        for item in tech["topics"]
        if item["dir"] == "02_Arrays_Strings_and_Hash_Tables"
    )

    assert topic["hasDrills"] is True
    assert topic["hasConcepts"] is True
    assert topic["notesFile"] == "notes.md"


def test_resolve_under_allows_paths_within_root(tmp_path: Path) -> None:
    root = tmp_path / "content"
    nested_file = root / "topic" / "notes.md"
    nested_file.parent.mkdir(parents=True)
    nested_file.write_text("hello", encoding="utf-8")

    resolved = serve_module.resolve_under(root, "topic/notes.md")

    assert resolved == nested_file.resolve()


def test_resolve_under_rejects_path_traversal(tmp_path: Path) -> None:
    root = tmp_path / "content"
    root.mkdir()
    outside = tmp_path / "README.md"
    outside.write_text("secret", encoding="utf-8")

    resolved = serve_module.resolve_under(root, "../README.md")

    assert resolved is None


def test_build_health_payload_uses_release_info(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(
        serve_module,
        "get_release_info",
        lambda: {"tag": "v1.2.3", "commit": "abc123", "short_commit": "abc123", "source": "env"},
    )

    payload = serve_module.build_health_payload()

    assert payload == {
        "status": "ok",
        "release": {
            "tag": "v1.2.3",
            "commit": "abc123",
            "short_commit": "abc123",
            "source": "env",
        },
    }


def test_main_binds_requested_host_and_port(monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    recorded: dict[str, object] = {}

    class FakeServer:
        def __init__(self, address, handler):  # type: ignore[no-untyped-def]
            recorded["address"] = address
            recorded["handler"] = handler
            self.daemon_threads = False

        def serve_forever(self) -> None:
            raise KeyboardInterrupt()

        def shutdown(self) -> None:
            recorded["shutdown"] = True

    monkeypatch.setattr(
        serve_module.argparse.ArgumentParser,
        "parse_args",
        lambda self: serve_module.argparse.Namespace(host="0.0.0.0", port=9099),
    )
    monkeypatch.setattr(
        serve_module,
        "build_content_index",
        lambda: {"technologies": [{"topics": []}]},
    )
    monkeypatch.setattr(serve_module, "ThreadingHTTPServer", FakeServer)

    serve_module.main()

    captured = capsys.readouterr()
    assert recorded["address"] == ("0.0.0.0", 9099)
    assert recorded["shutdown"] is True
    assert "http://0.0.0.0:9099" in captured.out


def test_send_ok_sets_no_cache_and_skips_body_for_head() -> None:
    handler = serve_module.StudyHandler.__new__(serve_module.StudyHandler)
    recorded: list[tuple[str, str]] = []
    body = b'console.log("study guide");'

    handler.wfile = io.BytesIO()
    handler.send_response = lambda code: recorded.append(("status", str(code)))  # type: ignore[method-assign]
    handler.send_header = lambda key, value: recorded.append((key, value))  # type: ignore[method-assign]
    handler.end_headers = lambda: recorded.append(("end_headers", ""))  # type: ignore[method-assign]

    handler._send_ok(  # type: ignore[attr-defined]
        content_type="application/javascript; charset=utf-8",
        include_body=False,
        body=body,
        cache_control="no-store",
    )

    assert ("status", "200") in recorded
    assert ("Content-Length", str(len(body))) in recorded
    assert ("Cache-Control", "no-store") in recorded
    assert ("Pragma", "no-cache") in recorded
    assert ("Expires", "0") in recorded
    assert handler.wfile.getvalue() == b""


def test_send_ok_sets_cors_for_content_api() -> None:
    handler = serve_module.StudyHandler.__new__(serve_module.StudyHandler)
    recorded: list[tuple[str, str]] = []
    body = b"{}"

    handler.wfile = io.BytesIO()
    handler.send_response = lambda code: recorded.append(("status", str(code)))  # type: ignore[method-assign]
    handler.send_header = lambda key, value: recorded.append((key, value))  # type: ignore[method-assign]
    handler.end_headers = lambda: None  # type: ignore[method-assign]

    handler._send_ok(  # type: ignore[attr-defined]
        content_type="application/json",
        include_body=True,
        body=body,
        allow_cors=True,
        cache_control="no-store",
    )

    assert ("Access-Control-Allow-Origin", "*") in recorded
    assert handler.wfile.getvalue() == body
