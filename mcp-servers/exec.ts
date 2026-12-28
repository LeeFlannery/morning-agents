// The user's own PATH comes first, so the servers see the same tools as the
// user's terminal. The rest is for runs that start with a minimal PATH, such
// as from cron.
export const PATH = [process.env.PATH, "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"].filter(Boolean).join(":");

export async function run(cmd: string, args: string[]): Promise<{ stdout: string; stderr: string; ok: boolean }> {
  const path = Bun.which(cmd, { PATH });
  if (!path) return { stdout: "", stderr: `${cmd} is not installed`, ok: false };

  const proc = Bun.spawn([path, ...args], { env: { ...process.env, PATH }, stderr: "pipe" });
  const [stdout, stderr] = await Promise.all([
    new Response(proc.stdout).text(),
    new Response(proc.stderr).text(),
  ]);
  return { stdout, stderr, ok: (await proc.exited) === 0 };
}
