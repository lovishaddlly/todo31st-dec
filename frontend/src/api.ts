export interface AuthSession {
  account_id: string;
  email: string;
  session_id: string;
  expires_at: string;
}

export type TaskStatus = "Open" | "Overdue" | "Completed";

export interface TaskItem {
  task_id: string;
  owner_account_id: string;
  title: string;
  description: string | null;
  deadline_utc: string;
  completed_at: string | null;
  status: TaskStatus;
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

export async function fetchTasks(
  status: "All" | TaskStatus = "All",
): Promise<{ tasks: TaskItem[]; server_time_utc: string }> {
  const res = await fetch(`/api/tasks?status=${encodeURIComponent(status)}`, {
    credentials: "same-origin",
  });
  const data = await parseJsonSafe(res);
  if (!res.ok) {
    const err = extractError(data, "Failed to load tasks");
    throw new ApiRequestError(err.detail, res.status);
  }
  return data as { tasks: TaskItem[]; server_time_utc: string };
}

export async function createTask(payload: {
  title: string;
  description: string | null;
  deadline_utc: string;
}): Promise<TaskItem> {
  const res = await fetch("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: JSON.stringify(payload),
  });
  const data = await parseJsonSafe(res);
  if (!res.ok) {
    const err = extractError(data, "Unable to create task");
    throw new ApiRequestError(err.detail, res.status, err.field);
  }
  return data as TaskItem;
}

export async function updateTask(
  taskId: string,
  payload: {
    title: string;
    description: string | null;
    deadline_utc: string;
  },
): Promise<TaskItem> {
  const res = await fetch(`/api/tasks/${encodeURIComponent(taskId)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: JSON.stringify(payload),
  });
  const data = await parseJsonSafe(res);
  if (!res.ok) {
    const err = extractError(data, "Unable to update task");
    throw new ApiRequestError(err.detail, res.status, err.field);
  }
  return data as TaskItem;
}

export async function completeTask(taskId: string): Promise<TaskItem> {
  const res = await fetch(`/api/tasks/${encodeURIComponent(taskId)}/complete`, {
    method: "POST",
    credentials: "same-origin",
  });
  const data = await parseJsonSafe(res);
  if (!res.ok) {
    const err = extractError(data, "Unable to complete task");
    throw new ApiRequestError(err.detail, res.status);
  }
  return data as TaskItem;
}

export async function deleteTask(
  taskId: string,
): Promise<{ deleted: boolean; task_id: string }> {
  const res = await fetch(`/api/tasks/${encodeURIComponent(taskId)}`, {
    method: "DELETE",
    credentials: "same-origin",
  });
  const data = await parseJsonSafe(res);
  if (!res.ok) {
    const err = extractError(data, "Unable to delete task");
    throw new ApiRequestError(err.detail, res.status);
  }
  return data as { deleted: boolean; task_id: string };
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

export function localInputToUtcIso(localValue: string): string {
  const trimmed = localValue.trim();
  if (!trimmed) {
    return "";
  }
  const match = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?$/.exec(
    trimmed,
  );
  if (!match) {
    return trimmed;
  }
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const hour = Number(match[4]);
  const minute = Number(match[5]);
  const second = match[6] ? Number(match[6]) : 0;
  const localDate = new Date(year, month - 1, day, hour, minute, second, 0);
  if (
    Number.isNaN(localDate.getTime()) ||
    localDate.getFullYear() !== year ||
    localDate.getMonth() !== month - 1 ||
    localDate.getDate() !== day
  ) {
    return trimmed;
  }
  return localDate.toISOString().replace(".000Z", "Z");
}

export function toLocalDatetimeInputValue(deadlineUtc: string): string {
  const date = new Date(deadlineUtc);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  const year = String(date.getFullYear());
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${year}-${month}-${day}T${hours}:${minutes}`;
}

export function formatLocalDeadline(deadlineUtc: string): string {
  const date = new Date(deadlineUtc);
  if (Number.isNaN(date.getTime())) {
    return deadlineUtc;
  }
  const year = String(date.getFullYear());
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const timeStr = new Intl.DateTimeFormat("en-US", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  }).format(date);
  const tzParts = new Intl.DateTimeFormat("en-US", {
    timeZoneName: "short",
  }).formatToParts(date);
  const tzName = tzParts.find((part) => part.type === "timeZoneName")?.value ?? "Local";

  const offsetMinutes = -date.getTimezoneOffset();
  const sign = offsetMinutes >= 0 ? "+" : "-";
  const absMinutes = Math.abs(offsetMinutes);
  const offsetHours = Math.floor(absMinutes / 60);
  const remMinutes = absMinutes % 60;
  const offsetLabel =
    remMinutes === 0
      ? `UTC${sign}${String(offsetHours)}`
      : `UTC${sign}${String(offsetHours)}:${String(remMinutes).padStart(2, "0")}`;

  return `${year}-${month}-${day} ${timeStr} ${tzName} (${offsetLabel})`;
}
