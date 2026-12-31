export interface AuthSession {
  account_id: string;
  email: string;
  session_id: string;
  expires_at: string;
}

export interface ApiErrorPayload {
  detail?: string;
  field?: string;
}

export class ApiRequestError extends Error {
  status: number;
  field?: string;

  constructor(message: string, status: number, field?: string) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
    this.field = field;
  }
}

async function parseJsonSafe(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) {
    return null;
  }
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return null;
  }
}

function extractError(
  body: unknown,
  fallback: string,
): { detail: string; field?: string } {
  if (typeof body === "object" && body !== null) {
    const record = body as ApiErrorPayload;
    return {
      detail: typeof record.detail === "string" ? record.detail : fallback,
      field: typeof record.field === "string" ? record.field : undefined,
    };
  }
  return { detail: fallback };
}

export async function signUp(
  email: string,
  password: string,
): Promise<{ account_id: string; email: string }> {
  const res = await fetch("/api/auth/signup", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: JSON.stringify({ email, password }),
  });
  const data = await parseJsonSafe(res);
  if (!res.ok) {
    const err = extractError(data, "Unable to create account");
    throw new ApiRequestError(err.detail, res.status, err.field);
  }
  return data as { account_id: string; email: string };
}

export async function signIn(email: string, password: string): Promise<AuthSession> {
  const res = await fetch("/api/auth/signin", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: JSON.stringify({ email, password }),
  });
  const data = await parseJsonSafe(res);
  if (!res.ok) {
    const err = extractError(data, "Invalid email or password");
    throw new ApiRequestError(err.detail, res.status, err.field);
  }
  return data as AuthSession;
}

export async function signOut(): Promise<void> {
  const res = await fetch("/api/auth/signout", {
    method: "POST",
    credentials: "same-origin",
  });
  if (!res.ok && res.status !== 401) {
    const data = await parseJsonSafe(res);
    const err = extractError(data, "Unable to sign out");
    throw new ApiRequestError(err.detail, res.status);
  }
}

export async function fetchSession(): Promise<AuthSession> {
  const res = await fetch("/api/auth/session", {
    credentials: "same-origin",
  });
  const data = await parseJsonSafe(res);
  if (!res.ok) {
    const err = extractError(data, "Authentication required");
    throw new ApiRequestError(err.detail, res.status);
  }
  return data as AuthSession;
}

export async function fetchTasksShell(): Promise<{ tasks: unknown[] }> {
  const res = await fetch("/api/tasks?status=All", {
    credentials: "same-origin",
  });
  const data = await parseJsonSafe(res);
  if (!res.ok) {
    const err = extractError(data, "Failed to load tasks");
    throw new ApiRequestError(err.detail, res.status);
  }
  return data as { tasks: unknown[] };
}

export async function fetchNotificationsShell(): Promise<{
  notifications: unknown[];
  unread_count: number;
}> {
  const res = await fetch("/api/notifications", {
    credentials: "same-origin",
  });
  const data = await parseJsonSafe(res);
  if (!res.ok) {
    const err = extractError(data, "Failed to load notifications");
    throw new ApiRequestError(err.detail, res.status);
  }
  return data as { notifications: unknown[]; unread_count: number };
}
