"""Single source of truth for the lab report's table of contents.

Both the DOCX builder and the PDF page-number extractor import this list, so a
heading can never appear in the report without a TOC entry (the builder asserts
the two match at the end of a run).
"""

from __future__ import annotations

TOC_ENTRIES: list[tuple[int, str]] = [
    (1, "1. Introduction"),
    (1, "2. Requirements Analysis"),
    (2, "2.1 Functional Requirements"),
    (2, "2.2 Non-Functional Requirements"),
    (2, "2.3 Use Cases and Interface"),
    (1, "3. Development Process Model"),
    (1, "4. System Design and Architecture"),
    (2, "4.1 Technology Stack"),
    (2, "4.2 Architecture"),
    (2, "4.3 Data and Invariants"),
    (2, "4.4 Design Patterns"),
    (2, "4.5 UML Class Diagram"),
    (2, "4.6 Key Interactions"),
    (1, "5. Implementation and Testing"),
    (2, "5.1 Functional Modules"),
    (2, "5.2 TDD and Test Layers"),
    (2, "5.3 Coverage and Quality"),
    (2, "5.4 End-to-End and CI"),
    (2, "5.5 System Walkthrough"),
    (1, "6. Configuration Management and Git Workflow"),
    (2, "6.1 Repository and Branches"),
    (2, "6.2 Accepted Review: PR #10"),
    (2, "6.3 Rejected / Revised Review: PR #8"),
    (2, "6.4 Merge Conflict: PR #14"),
    (2, "6.5 Releases and Disclosure"),
    (1, "7. Additional Tool: OpenAPI and Swagger UI"),
    (2, "7.1 Reason and Alternative"),
    (2, "7.2 Actual Use"),
    (1, "8. AI Tool Usage Statement"),
    (1, "9. Learning Log"),
    (1, "10. Reflection Essay"),
    (1, "11. Conclusion and Future Improvements"),
    (1, "12. References"),
    (1, "13. Appendix: Evidence Checklist and Quick Reference"),
    (2, "13.1 Evidence Checklist"),
    (2, "13.2 Demo Accounts and Run"),
    (2, "13.3 Project Pull-Request Index"),
    (2, "13.4 Viva Quick Reference"),
]
