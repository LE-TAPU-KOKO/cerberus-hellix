export function rangeStudy(exercise?: { room: string; choice: string }) {
  switch (exercise?.room) {
    case "access":
      return "First contact";
    case "office":
      return ["parent", "mutual", "dependent"].includes(exercise.choice)
        ? "Coordination"
        : "Legitimacy";
    case "lab":
      return "Rare attacks";
    default:
      return "Source removal";
  }
}
