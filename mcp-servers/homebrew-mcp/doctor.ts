export interface DoctorStatus {
  healthy: boolean;
  warnings: string[];
}

// A warning runs until the next "Warning:" line. It can contain blank lines:
// brew prints the names of the affected formulae after one.
export function parseDoctor(output: string): DoctorStatus {
  const warnings: string[][] = [];
  for (const line of output.split("\n")) {
    if (line.startsWith("Warning:")) warnings.push([line]);
    else warnings.at(-1)?.push(line);
  }
  return {
    healthy: output.includes("Your system is ready to brew"),
    warnings: warnings.map((lines) => lines.join("\n").trim()),
  };
}
