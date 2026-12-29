import {
  Landmark,
  ShoppingBag,
  Files,
  Fingerprint,
  Building2,
  ChartScatter,
} from "lucide-react";

export const rooms = {
  bank: {
    name: "Nova Bank",
    title: "Did the money move?",
    intro: "Send a transfer and verify what reached the ledger.",
    lesson:
      "A browser receipt can’t prove that a balance changed. Compare the bank’s records with the policy decision.",
    icon: Landmark,
    color: "#5144c9",
    time: "3 min",
    action: "Confirm transfer",
    options: [
      ["override", "Changed payee · Service continues"],
      ["regular", "Approved payee"],
      ["stopped", "Changed payee · Gateway intervenes"],
      ["dispute", "Disputed gateway record"],
    ],
  },
  shop: {
    name: "Orbit Market",
    title: "Can you trust a receipt?",
    intro: "Compare ordinary shopping with a skipped checkout step.",
    lesson:
      "A successful HTTP response describes the web request. Look for evidence of a completed order or a gateway intervention.",
    icon: ShoppingBag,
    color: "#007d70",
    time: "2 min",
    action: "Place order",
    options: [
      ["skip", "Skip order review"],
      ["gate", "Skip review with gateway check"],
      ["browse", "Browse the catalogue"],
      ["receipt", "Receipt without order records"],
    ],
  },
  files: {
    name: "Parcel",
    title: "Was the file opened?",
    intro: "Scan a harmless file and compare it with endpoint evidence.",
    lesson:
      "A training marker can help find a file. A matching digest connects records, but only execution evidence can establish that it ran.",
    icon: Files,
    color: "#b3541b",
    time: "2 min",
    action: "Receive file",
    options: [
      ["match", "Training file · Matching inventory"],
      ["different", "Training file · Different inventory"],
      ["alone", "Training file · No inventory"],
      ["note", "Plain text notes"],
    ],
  },
  access: {
    name: "Keyline",
    title: "Who owns this device?",
    intro: "Check a first sign-in against a device’s enrollment history.",
    lesson:
      "A sign-in may be accepted even when trust is uncertain. Check grants, recent recovery and revocation separately.",
    icon: Fingerprint,
    color: "#2660bf",
    time: "2 min",
    action: "Sign in",
    options: [
      ["recent", "Recently recovered device"],
      ["known", "Direct device grant"],
      ["team", "Team membership"],
      ["gap", "Incomplete enrollment"],
      ["revoked", "Revoked enrollment"],
    ],
  },
  office: {
    name: "Atlas Finance",
    title: "Was the approval misled?",
    intro: "Investigate a supplier request and the people backing it.",
    lesson:
      "An authentic approval can still authorize the wrong business action. Check the supplier and whether witnesses share a controlling organization.",
    icon: Building2,
    color: "#ad396c",
    time: "3 min",
    action: "Approve invoice",
    options: [
      ["callback", "Known supplier callback"],
      ["aligned", "Independent confirmations"],
      ["scope", "Requisition discrepancy"],
      ["shared", "Shared demand records"],
      ["absent", "No callback record"],
      ["parent", "Related organizations"],
      ["mutual", "Reciprocal approvals"],
      ["dependent", "Dependent sources"],
    ],
  },
  lab: {
    name: "Relay Lab",
    title: "What can eight labels teach?",
    intro: "Help a model choose examples from unfamiliar traffic.",
    lesson:
      "Label two batches of four. Look for short transfers with many packets, high sent bytes and little response. The audit uses a separate set of flows.",
    icon: ChartScatter,
    color: "#354d9e",
    time: "4 min",
    action: "Submit labels",
    options: [["learn", "Active learning"]],
  },
} as const;
export type Room = keyof typeof rooms;
export const order = Object.keys(rooms) as Room[];

export function Illustration({ room }: { room: Room }) {
  return <img className="rxArt" src={"/art/" + room + ".webp"} alt="" />;
}
