"""Print the Review I draft, architecture sheets and rehearsal guide. Windows, ReportLab and PyMuPDF."""

from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics as met
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
import fitz

out = Path(__file__).resolve().parent
W, H = A4
for name, f in [("S", "segoeui"), ("B", "seguisb"), ("D", "segoeuib"), ("M", "consola")]:
    met.registerFont(TTFont(name, "C:/Windows/Fonts/" + f + ".ttf"))
ink = "#111f37"
muted = "#435673"
blue = "#1747b1"
teal = "#096454"
edge = "#cbd6e4"
pale = "#eef4fc"
slate = "#283952"


def begin(file, title, total):
    global c, pages
    pages = total
    c = Canvas(str(out / file), pagesize=A4, pageCompression=1)
    c.setTitle(title)
    c.setAuthor("Cerberus Hellix")


def text(x, y, s, sz=11, f="S", col=ink, align="left"):
    c.setFillColor(HexColor(col))
    c.setFont(f, sz)
    getattr(
        c, {"left": "drawString", "center": "drawCentredString", "right": "drawRightString"}[align]
    )(x, H - y, s)


def line(x, y, u, v, col=edge, w=0.8):
    c.setLineWidth(w)
    c.setStrokeColor(HexColor(col))
    c.line(x, H - y, u, H - v)


def box(x, y, w, h, fill=pale, r=7):
    c.setFillColor(HexColor(fill))
    c.roundRect(x, H - y - h, w, h, r, fill=1, stroke=0)


def para(y, s, sz=11.7, lead=17, x=44, w=507, col=slate, f="S"):
    for ln in simpleSplit(s, f, sz, w):
        text(x, y, ln, sz, f, col)
        y += lead
    return y


def page(n, title, sub, kind="PROJECT REVIEW  I    /    DRAFT"):
    text(44, 42, "CERBERUS   /   HELLIX", 11, "D", blue)
    text(551, 42, kind, 9, "M", muted, "right")
    line(44, 57, 551, 57)
    line(44, 57, 115, 57, blue, 2)
    text(43, 99, title, 25 if len(title) < 35 else 22, "D")
    y = para(127, sub, 12.4, 17, col=muted)
    line(44, 790, 551, 790)
    text(44, 810, "Cerberus Hellix   /   Local investigation workstation   /   0.25", 9, "S", muted)
    text(551, 810, f"{n:02}   /   {pages:02}", 10, "M", blue, "right")
    return y + 13


def section(y, title, s):
    text(44, y, title, 14, "B", ink)
    return para(y + 22, s) + 20


def entry(y, no, title, s):
    box(44, y - 14, 30, 26, pale, 6)
    text(59, y + 3, no, 10, "B", blue, "center")
    text(88, y, title, 13, "B")
    return para(y + 20, s, 11.35, 16, 88, 459) + 19


def call(y, title, s):
    h = 45 + len(simpleSplit(s, "S", 11.35, 475)) * 16
    box(44, y, 507, h, "#eaf5f2")
    text(59, y + 22, title, 11.5, "B", teal)
    para(y + 42, s, 11.35, 16, 59, 475)
    return y + h


def table(y, head, rows, widths):
    x = 44
    box(44, y, 507, 29, ink, 4)
    for title, w in zip(head, widths):
        text(x + 9, y + 19, title, 10, "B", "#ffffff")
        x += w
    y += 29
    for i, row in enumerate(rows):
        x = 44
        height = (
            16
            + max(
                len(simpleSplit(s, "B" if j == 0 else "S", 10.6, w - 18))
                for j, (s, w) in enumerate(zip(row, widths))
            )
            * 14.4
        )
        if i % 2 == 0:
            box(44, y, 507, height, "#f4f7fb", 0)
        for j, (s, w) in enumerate(zip(row, widths)):
            para(
                y + 18,
                s,
                10.6,
                14.4,
                x + 9,
                w - 18,
                ink if j == 0 else slate,
                "B" if j == 0 else "S",
            )
            x += w
        y += height
        line(44, y, 551, y)
    return y + 24


def end(y):
    print(c.getPageNumber(), round(y))
    c.showPage()


def node(x, y, w, h, label, desc, accent=blue):
    box(x, y, w, h, "#ecf3fc" if accent == blue else "#e8f4f0")
    text(x + w / 2, y + 19, label, 11.6, "B", accent, "center")
    for i, ln in enumerate(desc.split("|")):
        assert met.stringWidth(ln, "S", 9.6) < w - 9, ln
        text(x + w / 2, y + 35 + i * 13, ln, 9.6, "S", ink, "center")


def arrow(x, y, v):
    line(x, y, x, v - 2, muted, 1.1)
    line(x - 3.5, v - 6, x, v - 1, muted, 1.1)
    line(x + 3.5, v - 6, x, v - 1, muted, 1.1)


def architecture(y):
    for x, title, desc in [
        (44, "Protect", "Live headers or TCP|connection samples"),
        (217, "Range", "Signed training events|and selected variations"),
        (390, "Studio", "Imported records and|linked tool reports"),
    ]:
        node(x, y, 161, 61, title, desc)
        arrow(x + 80.5, y + 61, y + 80)
    node(
        44,
        y + 80,
        507,
        48,
        "Local FastAPI service",
        "Validate the input format, separate training data and freeze the evidence snapshot.",
    )
    arrow(297.5, y + 128, y + 146)
    node(
        44,
        y + 146,
        507,
        48,
        "Transaction and context builder",
        "Group records by transaction and time. Link account, resource, action and device where available.",
    )
    for x in (167, 428):
        arrow(x, y + 194, y + 212)
    node(
        44,
        y + 212,
        246,
        62,
        "Detection and triage",
        "Traffic flags, request scores, local rules|and optional behavior or file signals",
    )
    node(
        305,
        y + 212,
        246,
        62,
        "Outcome verification",
        "Check signatures, authority, event order,|shared identifiers and contradictions.",
        teal,
    )
    for x in (167, 428):
        arrow(x, y + 274, y + 292)
    node(
        44,
        y + 292,
        507,
        48,
        "Investigation report",
        "Keep the advisory signals separate from the verdict, supporting records and missing evidence.",
        teal,
    )
    for x, title, desc in [
        (44, "Protect assistant", "Answer a question and|open its cited events."),
        (217, "Local SQLite history", "Save sessions, results|and learning records."),
        (390, "Studio and export", "Inspect checks, compare|sources or save a report."),
    ]:
        arrow(x + 80.5, y + 340, y + 358)
        node(x, y + 358, 161, 62, title, desc)
    return y + 444


begin("Review-I.pdf", "Cerberus Hellix | Project Review I", 7)
y = page(
    1,
    "Project Abstract",
    "Cerberus Hellix is a local application for investigating network activity and verifying the outcome of a suspected security incident.",
)
y = section(
    y,
    "Purpose",
    "A security alert identifies activity worth checking. The person reviewing it still needs to know whether a request was stopped or caused a change. This project investigates how to answer that question when the available evidence varies in quality and completeness.",
)
y = section(
    y,
    "Method",
    "The workstation provides three connected views. Protect observes traffic on an authorized computer and summarizes it without saving packet contents. Range supplies signed, fictional application records for experiments that can be repeated in a classroom. Studio shows the detailed investigation, including which sources contributed to a conclusion.",
)
y = (
    para(
        y - 6,
        "The software groups related events by transaction. It checks who issued each record, whether the records refer to the same action and whether they occurred in a credible order. Machine learning and rules help prioritize evidence. A separate verification policy decides which outcome the evidence supports. An assistant explains the result and links it to the relevant records.",
    )
    + 21
)
y = section(
    y,
    "Demonstrated result",
    "In a controlled banking exercise, a policy denies a transfer. A service accepts it and the ledger records a debit. The complete evidence supports confirmed impact. Removing the ledger changes the finding to an attempt. Restoring the same record restores the original conclusion.",
)
y = call(
    y - 4,
    "Scope of the review",
    "This prototype extends the earlier AEGIS-Ω intrusion detection project. The exercise demonstrates evidence handling. The live monitor cannot read encrypted transaction contents or certify that a computer is safe.",
)
end(y)
y = page(
    2,
    "Problem Statement",
    "How can an investigator distinguish an attempted action from a completed unauthorized change when some records are missing or unreliable?",
)
y = section(
    y,
    "A common ambiguity",
    "Suppose a user tries to send ₹10,000. A security policy rejects the new recipient, yet the website displays a success message. The investigator must determine whether the application acted on the request and whether the balance actually changed.",
)
y = table(
    y - 7,
    ["Evidence", "What it establishes", "What remains unknown"],
    [
        (
            "Traffic summary",
            "The device exchanged data with a peer on a particular port.",
            "The contents and business purpose of an encrypted transaction.",
        ),
        (
            "Detector alert",
            "A rule or model identified a condition worth reviewing.",
            "Whether the request reached the application or changed data.",
        ),
        (
            "Web response",
            "The server returned a particular status to the client.",
            "Whether the intended business action took effect.",
        ),
        (
            "Ledger entry",
            "A trusted ledger recorded a debit.",
            "Whether this is the same action and whether it was authorized.",
        ),
    ],
    [112, 192, 203],
)
y = section(
    y + 3,
    "Why the problem is difficult",
    "A new device has little behavioral history. Two reports may depend on the same source. A record may be delayed, missing or inconsistent with another record. An authentic approval may even refer to the wrong recipient. Treating each signal as an independent vote can give the reviewer false confidence.",
)
y = call(
    y - 4,
    "Decision required",
    "Report the strongest conclusion supported by the evidence. Show which records justify it, which checks failed and which missing source would help resolve the case.",
)
end(y)
y = page(
    3,
    "Project Objectives",
    "The main objective is to make a security investigation repeatable and understandable to a reviewer who has limited experience with network analysis.",
)
for i, (h, s) in enumerate(
    [
        (
            "Observe authorized device activity",
            "Start and stop monitoring from the browser. Display the selected source, elapsed time, traffic groups and capture limitations. Verify that a stopped session opens as a report.",
        ),
        (
            "Relate events to the same action",
            "Match the service, trace, user, resource, operation and change identifier when supplied. Check the order and time window before treating records as one transaction.",
        ),
        (
            "Separate suspicion from impact",
            "Use traffic flags, local rules and applicable model scores for triage. Require corroborating application and audit evidence before confirming an unauthorized effect.",
        ),
        (
            "Measure sensitivity to missing evidence",
            "Rerun the same case while withholding one record at a time. Preserve each snapshot and compare the resulting verdicts. Restore the record to test reproducibility.",
        ),
        (
            "Explain a conclusion in ordinary language",
            "Allow the reviewer to ask what happened and inspect the cited events. Keep verification local even when an optional language model classifies the question.",
        ),
        (
            "Evaluate the complete workflow",
            "Check all 26 exercise variations through Protect and Studio. Repeat earlier cases against the reference verifier and test narrow screens, offline use and recovery after reload.",
        ),
    ],
    1,
):
    y = entry(y, f"{i:02}", h, s)
y = call(
    y - 2,
    "Acceptance example",
    "The same bank exercise must produce confirmed impact with all required records, an attempt without the ledger and suspected impact without the application action.",
)
end(y)
y = page(
    4,
    "Existing System and Proposed System",
    "The comparison uses the original AEGIS-Ω project as the baseline. Its hybrid detector and earlier outcome analysis provide the starting point for Hellix.",
)
y = table(
    y,
    ["Area", "Existing AEGIS-Ω", "Proposed Cerberus Hellix"],
    [
        (
            "Input",
            "Packet capture and extracted network flow features.",
            "Live metadata, imported observations and signed application examples remain distinct.",
        ),
        (
            "Detection",
            "Signature checks, an autoencoder, a bidirectional LSTM and a random forest classifier.",
            "Traffic review flags, optional scores for request paths and behavior, and local evidence rules. The input determines which checks can run.",
        ),
        (
            "Impact",
            "Earlier attack success analysis interprets whether activity succeeded or was blocked.",
            "A separate policy tests a denial, application action and recorded change for consistency and independent support.",
        ),
        (
            "Uncertainty",
            "A detector score describes a pattern learned from previous examples.",
            "A missing or conflicting record can weaken a verdict. The reviewer can withhold and restore evidence.",
        ),
        (
            "Explanation",
            "A technical dashboard presents detection results for analyst review.",
            "A guided exercise, a plain-language report and a detailed investigation share the evidence.",
        ),
        (
            "Evaluation",
            "The original hackathon scenario emphasized classification and a working demonstration.",
            "Regression cases, source removal, active labeling and browser tests check several parts of the workflow separately.",
        ),
    ],
    [94, 183, 230],
)
y = section(
    y,
    "What a user receives",
    "The report identifies the selected transaction, its outcome, the observations behind it and the next check. A reviewer can open the evidence in Studio or export the session for an independent review.",
)
y = para(
    y - 5,
    "The original performance figures belong to the earlier system. No new field accuracy figure is inferred from the demonstration.",
    11.4,
    16,
    col=muted,
)
end(y)
y = page(
    5,
    "Literature Survey",
    "Four sources inform the design. Each addresses a different question about detection, context or evaluation. The links below open the original publications.",
)
for title, author, url, desc in [
    (
        "Guide to Intrusion Detection and Prevention Systems",
        "Scarfone and Mell, NIST SP 800-94, 2007",
        "https://csrc.nist.gov/pubs/sp/800/94/final",
        "The guide describes network and host monitoring, detection methods and operational limits. Hellix separates device observations from records produced by an application or ledger. Each source answers a different part of the investigation.",
    ),
    (
        "Kitsune: An Ensemble of Autoencoders for Online Network Intrusion Detection",
        "Mirsky et al., NDSS, 2018  /  arXiv 1802.09089",
        "https://arxiv.org/abs/1802.09089",
        "Kitsune learns traffic patterns with small autoencoders and flags deviations. It motivates the use of anomaly scores for prioritization. A high score alone cannot identify which account or business record changed.",
    ),
    (
        "Temporal Graph Networks for Deep Learning on Dynamic Graphs",
        "Rossi et al., 2020  /  arXiv 2006.10637",
        "https://arxiv.org/abs/2006.10637",
        "The authors model interactions as a sequence of time-stamped events with memory. This motivates examining changes in account and device relationships. A new device with limited history also needs direct enrollment evidence.",
    ),
    (
        "Dos and Don’ts of Machine Learning in Computer Security",
        "Arp et al., 31st USENIX Security Symposium, 2022",
        "https://www.usenix.org/conference/usenixsecurity22/presentation/arp",
        "The study identifies evaluation pitfalls that can exaggerate security model performance. Hellix keeps the learning exercise, reference-policy comparisons and observations from a live device separate when reporting results.",
    ),
]:
    top = y
    y = para(y, title, 12.4, 16, col=blue, f="B")
    c.linkURL(url, (44, H - y + 1, 551, H - top + 13), relative=0)
    text(44, y + 1, author, 10, "B", muted)
    y = para(y + 21, desc, 11.1, 15.5) + 17
y = call(
    y - 6,
    "Design implication",
    "These sources motivate the project. They do not validate its results. The review tests whether a specific conclusion can be reproduced and challenged using the available evidence.",
)
end(y)
y = page(
    6,
    "System Architecture / Block Diagram",
    "One local service handles three input routes. Each route has a different level of visibility. The same report brings together detection signals and the verified outcome.",
)
y = architecture(y - 5)
y = section(
    y,
    "How the decision is made",
    "For confirmed unauthorized impact, Hellix requires a signed denial, a matching application action and an independent audit effect in order. It checks the signing domains and transaction identifiers within a five-minute window. Conflicts can make the result inconclusive.",
)
y = para(
    y - 5,
    "The optional online assistant receives the question and a list of topics. It has no authority to modify evidence or issue the final verdict.",
    11.2,
    16,
    col=muted,
)
end(y)
y = page(
    7,
    "Hardware and Software Requirements",
    "The following is a practical configuration for a local classroom demonstration. The suggested memory and storage allowances are estimates, not measured minimums.",
)
y = table(
    y,
    ["Hardware", "Recommended configuration"],
    [
        (
            "Computer",
            "64-bit Windows 10 or 11 laptop with a modern four-core processor and 8 GB of RAM. A discrete graphics card is optional.",
        ),
        (
            "Storage",
            "Allow 2 GB of free space for extraction, a separate installed copy, the video and local session history. Development tools need additional space.",
        ),
        (
            "Display and sound",
            "A 1366 × 768 or larger screen, a browser with JavaScript, and speakers or headphones. Use a 1080p display for the recorded walkthrough.",
        ),
        (
            "Connectivity",
            "An authorized network adapter is needed for live activity. The packaged exercises and MP4 work without an internet connection.",
        ),
    ],
    [131, 376],
)
y = table(
    y,
    ["Software", "Role and dependency"],
    [
        (
            "Local runtime",
            "Python 3.12, FastAPI and Uvicorn provide the local API. SQLite keeps session history. The workstation serves one trusted user on 127.0.0.1, port 8731.",
        ),
        (
            "Interface",
            "React, TypeScript, Vite and Three.js provide the browser interface. Static artwork is available without WebGL. Source builds require Node.js 22.12 or newer and uv.",
        ),
        (
            "Analysis",
            "NumPy, SciPy, ONNX Runtime and LightGBM support applicable model checks. Cryptography verifies signatures. YARA-X scans the harmless sample locally.",
        ),
        (
            "Monitoring",
            "Npcap enables supported packet capture on Windows. Without the driver, psutil samples established TCP connections. This mode cannot count packets or see UDP.",
        ),
        (
            "Optional services",
            "OpenRouter with GLM 5.3 Free requires connectivity and authorization. An offline question classifier remains available. No hosted service is needed for the review.",
        ),
    ],
    [131, 376],
)
end(y)
c.save()

begin("Architecture.pdf", "Cerberus Hellix | System and evidence diagrams", 2)
kind = "ENGINEERING    /    SYSTEM DESIGN"
y = page(
    1,
    "System architecture",
    "The browser opens the workstation on the same computer. Read the arrows from top to bottom. Each input has a different level of visibility.",
    kind,
)
y = architecture(y)
y = section(
    y,
    "Boundary between the device and online services",
    "Protect uses local packet headers or a sample of TCP connections. Range uses a separate training registry. Studio accepts files selected by the operator. All three send their inputs to the local Python service.",
)
y = para(
    y - 5,
    "The optional OpenRouter connection routes a typed question to a supported topic. The software constructs the answer from the selected local report. This route has no control over the sensor, history or decision rules.",
    11.4,
    16,
)
end(y)
y = page(
    2,
    "Evidence and decision flow",
    "Nova Bank training case    /    One ₹10,000 transfer to a changed recipient",
    kind,
)
for x, a, b in [
    (44, "01   Policy decision", "Transfer denied|Authorization source"),
    (217, "02   Application action", "Transfer accepted|Service source"),
    (390, "03   Recorded effect", "Debit committed|Ledger source"),
]:
    node(x, y, 161, 62, a, b)
    arrow(x + 80.5, y + 62, y + 81)
node(
    44,
    y + 81,
    507,
    61,
    "Match the event chain",
    "Verify scope, signatures, source independence and order. Match the service, trace, actor,|resource, operation and change identifier. Check for competing or inconsistent observations.",
)
arrow(297, y + 142, y + 161)
node(
    44,
    y + 161,
    507,
    49,
    "Impact confirmed",
    "The policy rejected this action and the matching application and ledger events show it took effect.",
    teal,
)
y = table(
    y + 232,
    ["Experiment", "Finding", "Reason"],
    [
        (
            "Keep all three",
            "Impact confirmed",
            "The independent evidence connects the denial to a completed debit.",
        ),
        (
            "Withhold the ledger",
            "Attempted",
            "The detector alert remains. The change in the balance is unverified.",
        ),
        (
            "Restore the ledger and withhold the action",
            "Impact suspected",
            "The denial and debit are present. The matching service action is missing.",
        ),
        (
            "Restore all records",
            "Impact confirmed",
            "The original snapshot and verdict can be reproduced.",
        ),
        (
            "Choose a disputed gateway record",
            "Inconclusive",
            "A block conflicts with records showing that the transfer continued.",
        ),
    ],
    [140, 126, 241],
)
y = section(
    y,
    "What the experiment controls",
    "Only the records supplied to the verifier change in the removal test. The web response and alert remain fixed. Choosing a disputed gateway record starts a different scenario. The outcomes above describe these cases, not every possible transaction.",
)
end(y)
c.save()
kind = "REHEARSAL    /    KEEP SEPARATE"
begin("Presenter-Guide.pdf", "Hellix | Presenter rehearsal", 2)
y = page(
    1,
    "A three-minute walkthrough",
    "Practise once without the video. Begin with Range. The controlled experiment works without Wi-Fi, a packet driver or a language model account.",
    kind,
)
y = (
    call(
        y,
        "Opening line",
        "“This project investigates how we can tell whether a suspicious action actually succeeded. I will show the same bank transfer with one record removed, and you can check whether the answer changes.”",
    )
    + 29
)
for i, (a, b) in enumerate(
    [
        (
            "Open the exercise    /    0:00–0:30",
            "Open Range.cmd, choose Start guided tour and leave Nova Bank on the first scenario. Ask the reviewer to choose an amount. Click Start simulation, then Confirm transfer.",
        ),
        (
            "Read the evidence    /    0:30–1:00",
            "Use Show all if the timeline is playing. Point out the denied transfer, the application that accepted it and the ledger debit. Say “A web response tells us the request was handled. The ledger tells us whether money moved.”",
        ),
        (
            "Run the test    /    1:00–1:50",
            "Choose Impact confirmed and Stop & investigate. Withhold the last Audit record. The result becomes Attempted. Say “The evidence changed. We did not reverse the transaction.” Restore it. Remove Application alone for Impact suspected. Restore all records.",
        ),
        (
            "Check the answer    /    1:50–2:30",
            "Open in Protect. Ask What happened? Click a cited record. Close it and select Open in Studio. Explain that the same observation identifiers connect the two views.",
        ),
        (
            "Finish    /    2:30–3:00",
            "Return through Protect and Back to Range. Offer a second case, such as a blocked transfer. Explain which work came from the earlier project, who developed the extension and what you personally tested or changed.",
        ),
    ],
    1,
):
    y = entry(y, "0" + str(i), a, b)
y = para(
    y,
    "Video cues   /   00:30 live monitoring    ·    01:15 Range    ·    01:30 bank transfer    ·    02:30 record removal    ·    03:06 assistant    ·    03:20 Studio    ·    04:01 active learning",
    10.7,
    16,
    col=blue,
    f="B",
)
end(y)
y = page(
    2,
    "Questions and recovery steps",
    "Answer in your own words. If the reviewer asks about an unfamiliar result, open the record and explain what is still unknown.",
    kind,
)
for i, (a, b) in enumerate(
    [
        (
            "What is an intrusion detection system?",
            "Software that looks for activity worth investigating. This monitor observes and reports. It does not block traffic or remove malicious files.",
        ),
        (
            "Where does AI help?",
            "Models help rank unusual requests when the right data is present. The assistant classifies a question. The verification policy applies fixed checks to determine the outcome.",
        ),
        (
            "Why use a fictional bank?",
            "Live network headers cannot reveal a bank’s private ledger. The training case supplies signed examples so the reviewer can repeat a known experiment without affecting anyone.",
        ),
        (
            "What does a signature prove?",
            "A valid signature ties the record to a trusted signing key and detects later edits. The issuer can still be wrong. We also check scope, independence, timing and conflicting records.",
        ),
        (
            "Is the project accurate?",
            "The earlier 140-case comparison checks agreement with the reference policy. The 26 exercises check behavior. Neither figure measures how many attacks it will find on an unfamiliar network.",
        ),
        (
            "What if capture or the internet fails?",
            "Use Range.cmd and the offline assistant. If authorized, TCP sampling is available in Protect settings. A quiet session cannot prove safety. Play the downloaded MP4 if the app cannot start.",
        ),
    ],
    1,
):
    y = entry(y, "0" + str(i), a, b)
y = call(
    y,
    "Contribution check",
    "Name the original AEGIS-Ω project and its contributors. Describe the help received and show only work you actually performed as your own. A useful personal exercise is to record your predictions and compare them with three reruns.",
)
end(y)
c.save()
doc = fitz.open(out / "Architecture.pdf")
for i, pg in enumerate(doc):
    (out / ("System-architecture.svg" if not i else "Evidence-flow.svg")).write_text(
        pg.get_svg_image(), encoding="utf8"
    )
for path in out.glob("*.pdf"):
    with fitz.open(path) as pdf:
        for pg in pdf:
            assert abs(pg.rect.width - W) < 0.01 and abs(pg.rect.height - H) < 0.01
            for x0, y0, x1, y1, *rest in pg.get_text("words"):
                assert x0 > 26 and x1 < W - 26 and y0 > 23 and y1 < H - 20, (path, pg.number, rest)
