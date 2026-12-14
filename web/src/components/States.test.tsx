import type { UseQueryResult } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeAll, describe, expect, it, vi } from "vitest";

import i18n from "../i18n";
import { ApiError } from "../lib/api";
import { tr } from "../locales/tr";
import { Async } from "./States";

function query<T>(state: Partial<UseQueryResult<T, ApiError>>): UseQueryResult<T, ApiError> {
  return {
    isPending: false,
    isError: false,
    refetch: vi.fn(),
    ...state,
  } as unknown as UseQueryResult<T, ApiError>;
}

describe("Async", () => {
  beforeAll(async () => {
    await i18n.changeLanguage("tr");
  });

  it("shows a busy skeleton while loading", () => {
    render(<Async query={query<number[]>({ isPending: true })}>{() => "done"}</Async>);
    expect(screen.getByRole("status")).toHaveAttribute("aria-busy", "true");
  });

  it("shows the error with a retry that refetches", () => {
    const q = query<number[]>({ isError: true, error: new ApiError(500, "HTTP 500") });
    render(<Async query={q}>{() => "done"}</Async>);
    expect(screen.getByRole("alert")).toHaveTextContent("HTTP 500");
    fireEvent.click(screen.getByRole("button", { name: tr.state.retry }));
    expect(q.refetch).toHaveBeenCalledOnce();
  });

  it("shows the empty state, then the data", () => {
    const { rerender } = render(
      <Async query={query<number[]>({ data: [] })} isEmpty={(d) => d.length === 0}>
        {(d) => `n=${String(d.length)}`}
      </Async>,
    );
    expect(screen.getByText(tr.state.empty)).toBeInTheDocument();
    rerender(
      <Async query={query<number[]>({ data: [1, 2] })} isEmpty={(d) => d.length === 0}>
        {(d) => `n=${String(d.length)}`}
      </Async>,
    );
    expect(screen.getByText("n=2")).toBeInTheDocument();
  });
});
