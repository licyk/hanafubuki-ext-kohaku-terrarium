import { expect, test } from "bun:test";
import { manager } from "../src/shared/manager";

function fixture(running = false, fail = false) {
  const calls: unknown[] = [];
  const page = manager({
    async read<T>(name: string) {
      return (
        name === "status"
          ? { installed: "3.0.0rc1", running }
          : {
              latest: "3.0.0",
              hasUpdate: true,
              rows: [
                { version: "3.0.0" },
                { version: "3.0.0rc1" },
                { version: "2.2.7", disabled: "unsupported" },
              ],
            }
      ) as T;
    },
    async updateInstance(...args: unknown[]) {
      calls.push(args);
      if (fail) throw new Error("failed");
      return "activity-id";
    },
  });
  return { page, calls };
}

test("only one explicit update reaches the host until completion", async () => {
  const { page, calls } = fixture();
  await page.refresh();
  await page.change("2.2.7");
  await page.change("3.0.0rc1");
  await page.change("3.0.0", true);
  await page.change("3.0.0");
  expect(calls).toEqual([[{ version: "3.0.0" }, "update", { confirm: false }]]);
});

test("running instances cannot change version", async () => {
  const { page, calls } = fixture(true);
  await page.refresh();
  await page.change("3.0.0");
  expect(calls).toHaveLength(0);
});

test("rejected update unlocks the page", async () => {
  const { page } = fixture(false, true);
  await page.refresh();
  await page.change("3.0.0");
  expect(page.actionError).toBe("failed");
  expect(page.taskRunning).toBeFalse();
});
