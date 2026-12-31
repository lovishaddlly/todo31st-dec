import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import type { TaskItem } from "./api";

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

  it("creates, edits, validates, and clears task drafts on sign out", async () => {
    const user = userEvent.setup();
    window.history.pushState({}, "", "/my-tasks");
    let storedTasks: TaskItem[] = [];

    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url;
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/auth/session")) {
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
      if (url.includes("/api/tasks?")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              tasks: storedTasks,
              server_time_utc: "2026-12-28T10:00:00Z",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.endsWith("/api/tasks") && method === "POST") {
        const rawBody = typeof init?.body === "string" ? init.body : "{}";
        const body = JSON.parse(rawBody) as {
          title: string;
          description: string | null;
          deadline_utc: string;
        };
        if (!body.title.trim()) {
          return Promise.resolve(
            new Response(
              JSON.stringify({ detail: "Title is required.", field: "title" }),
              { status: 422, headers: { "Content-Type": "application/json" } },
            ),
          );
        }
        const created: TaskItem = {
          task_id: "tsk-1",
          owner_account_id: "acc-1",
          title: body.title.trim(),
          description: body.description,
          deadline_utc: body.deadline_utc,
          completed_at: null,
          status: "Open",
        };
        storedTasks = [created];
        return Promise.resolve(
          new Response(JSON.stringify(created), {
            status: 201,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.endsWith("/api/tasks/tsk-1") && method === "PUT") {
        const rawBody = typeof init?.body === "string" ? init.body : "{}";
        const body = JSON.parse(rawBody) as {
          title: string;
          description: string | null;
          deadline_utc: string;
        };
        const updated: TaskItem = {
          task_id: "tsk-1",
          owner_account_id: "acc-1",
          title: body.title.trim(),
          description: body.description,
          deadline_utc: body.deadline_utc,
          completed_at: null,
          status: "Open",
        };
        storedTasks = [updated];
        return Promise.resolve(
          new Response(JSON.stringify(updated), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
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
      expect(screen.getByRole("heading", { name: "My Tasks" })).toBeInTheDocument();
    });

    // Invalid blank title shows field error
    await user.type(screen.getByLabelText("Title"), "   ");
    await user.type(screen.getByLabelText("Deadline (Local Time)"), "2026-12-29T10:00");
    await user.click(screen.getByRole("button", { name: "Save Task" }));
    await waitFor(() => {
      expect(screen.getByText("Title is required.")).toBeInTheDocument();
    });

    // Valid create with omitted description
    const titleInput = screen.getByLabelText("Title");
    await user.clear(titleInput);
    await user.type(titleInput, "Submit report");
    await user.click(screen.getByRole("button", { name: "Save Task" }));

    await waitFor(() => {
      expect(screen.getByText("Submit report")).toBeInTheDocument();
    });

    // Edit task
    await user.click(screen.getByRole("button", { name: "Edit" }));
    await user.clear(screen.getByLabelText("Title"));
    await user.type(screen.getByLabelText("Title"), "Submit final report");
    await user.type(screen.getByLabelText("Description"), "Include Q4 metrics");
    await user.click(screen.getByRole("button", { name: "Save Task" }));

    await waitFor(() => {
      expect(screen.getByText("Submit final report")).toBeInTheDocument();
    });
    expect(screen.getByText("Include Q4 metrics")).toBeInTheDocument();

    // Sign out clears screen
    await user.click(screen.getByRole("button", { name: "Sign Out" }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign In" })).toBeInTheDocument();
    });
  });
});
