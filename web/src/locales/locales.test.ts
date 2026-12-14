import { describe, expect, it } from "vitest";

import { en } from "./en";
import { tr } from "./tr";

type Tree = { [key: string]: string | Tree };

function leaves(tree: Tree, prefix = ""): [string, string][] {
  return Object.entries(tree).flatMap(([key, value]) =>
    typeof value === "string" ? [[`${prefix}${key}`, value]] : leaves(value, `${prefix}${key}.`),
  );
}

describe("locales", () => {
  const trLeaves = leaves(tr as unknown as Tree);
  const enLeaves = leaves(en as unknown as Tree);

  it("have the same keys", () => {
    expect(enLeaves.map(([k]) => k)).toEqual(trLeaves.map(([k]) => k));
  });

  it("have no empty strings", () => {
    expect([...trLeaves, ...enLeaves].filter(([, v]) => v.trim() === "")).toEqual([]);
  });

  it("use the same interpolation variables", () => {
    const vars = (s: string) => [...s.matchAll(/{{(\w+)}}/g)].map((m) => m[1]).sort();
    const enMap = new Map(enLeaves);
    for (const [key, value] of trLeaves) {
      expect(vars(enMap.get(key) ?? ""), key).toEqual(vars(value));
    }
  });
});
