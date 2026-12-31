import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";

describe("Authentication and My Tasks shell", () => {
  beforeEach(() => {
    window.history.pushState({}, "", "/sign-in");
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("redirects unauthenticated /my-tasks to /sign-in", async () => {
    window.history.pushState({}, "", "/my-tasks");
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Authentication required" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      }),
    );

    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign In" })).toBeInTheDocument();
    });
    expect(window.location.pathname).toBe("/sign-in");
  });

  it("signs up, signs in, opens My Tasks, and signs out", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url;
      if (url.endsWith("/api/auth/session")) {
        return Promise.resolve(
          new Response(JSON.stringify({ detail: "Authentication required" }), {
            status: 401,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.endsWith("/api/auth/signup")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({ account_id: "acc-1", email: "alice@example.test" }),
            { status: 201, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.endsWith("/api/auth/signin")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              account_id: "acc-1",
              email: "alice@example.test",
              session_id: "sess-1",
              expires_at: "2026-12-28T10:00:00Z",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/api/tasks")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({ tasks: [], server_time_utc: "2026-12-28T09:00:00Z" }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/api/notifications")) {
        return Promise.resolve(
          new Response(JSON.stringify({ notifications: [], unread_count: 0 }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.endsWith("/api/auth/signout")) {
        return Promise.resolve(
          new Response(JSON.stringify({ signed_out: true }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      return Promise.resolve(new Response(null, { status: 404 }));
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign In" })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "Create an account" }));
    expect(screen.getByRole("heading", { name: "Create Account" })).toBeInTheDocument();

    await user.type(screen.getByLabelText("Email"), "alice@example.test");
    await user.type(screen.getByLabelText("Password"), "PilotPass!123");
    await user.click(screen.getByRole("button", { name: "Sign Up" }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign In" })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "Fill Alice (User A)" }));
    await user.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "My Tasks" })).toBeInTheDocument();
    });
    expect(screen.getByText("0")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Sign Out" }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign In" })).toBeInTheDocument();
    });
  });
});
