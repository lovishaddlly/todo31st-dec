import type { SubmitEvent } from "react";
import { useCallback, useEffect, useState } from "react";
import {
  ApiRequestError,
  type AuthSession,
  type TaskItem,
  completeTask,
  createTask,
  deleteTask,
  fetchNotificationsShell,
  fetchSession,
  fetchTasks,
  formatLocalDeadline,
  localInputToUtcIso,
  signIn,
  signOut,
  signUp,
  toLocalDatetimeInputValue,
  updateTask,
} from "./api";

type RoutePath = "/sign-in" | "/sign-up" | "/my-tasks";
type FilterStatus = "All" | "Open" | "Overdue" | "Completed";

function resolveRoute(pathname: string): RoutePath {
  if (pathname === "/sign-up") {
    return "/sign-up";
  }
  if (pathname === "/my-tasks") {
    return "/my-tasks";
  }
  return "/sign-in";
}

export function App() {
  const [route, setRoute] = useState<RoutePath>(() =>
    resolveRoute(window.location.pathname),
  );
  const [session, setSession] = useState<AuthSession | null>(null);
  const [checkingAuth, setCheckingAuth] = useState<boolean>(true);
  const [bannerMessage, setBannerMessage] = useState<string>("");

  const navigate = useCallback((next: RoutePath) => {
    if (window.location.pathname !== next) {
      window.history.pushState({}, "", next);
    }
    setRoute(next);
  }, []);

  useEffect(() => {
    const onPopState = () => {
      setRoute(resolveRoute(window.location.pathname));
    };
    window.addEventListener("popstate", onPopState);
    return () => {
      window.removeEventListener("popstate", onPopState);
    };
  }, []);

  useEffect(() => {
    let active = true;
    fetchSession()
      .then((current) => {
        if (!active) return;
        setSession(current);
        if (window.location.pathname === "/") {
          navigate("/my-tasks");
        }
      })
      .catch(() => {
        if (!active) return;
        setSession(null);
        if (
          window.location.pathname === "/my-tasks" ||
          window.location.pathname === "/"
        ) {
          navigate("/sign-in");
        }
      })
      .finally(() => {
        if (active) {
          setCheckingAuth(false);
        }
      });
    return () => {
      active = false;
    };
  }, [navigate]);

  const handleSignedIn = useCallback(
    (nextSession: AuthSession) => {
      setBannerMessage("");
      setSession(nextSession);
      navigate("/my-tasks");
    },
    [navigate],
  );

  const handleSignedOut = useCallback(() => {
    setSession(null);
    navigate("/sign-in");
  }, [navigate]);

  if (checkingAuth && route === "/my-tasks") {
    return (
      <main className="auth-wrap" data-screen-id="SCR-003">
        <p>Checking session...</p>
      </main>
    );
  }

  if (route === "/sign-up") {
    return (
      <SignUpScreen
        onSuccess={() => {
          setBannerMessage("Account created. Sign in to continue.");
          navigate("/sign-in");
        }}
        onBack={() => {
          setBannerMessage("");
          navigate("/sign-in");
        }}
      />
    );
  }

  if (route === "/my-tasks" && session !== null) {
    return (
      <MyTasksScreen
        key={session.account_id}
        session={session}
        onSignedOut={handleSignedOut}
      />
    );
  }

  return (
    <SignInScreen
      bannerMessage={bannerMessage}
      onSignedIn={handleSignedIn}
      onGoSignUp={() => {
        setBannerMessage("");
        navigate("/sign-up");
      }}
    />
  );
}

function BrandMark() {
  return (
    <span className="brand-mark" aria-hidden="true">
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <path
          d="M3.5 8.5L6.5 11.5L12.5 4.5"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </span>
  );
}

function SignInScreen({
  bannerMessage,
  onSignedIn,
  onGoSignUp,
}: {
  bannerMessage: string;
  onSignedIn: (session: AuthSession) => void;
  onGoSignUp: () => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [emailError, setEmailError] = useState("");
  const [passwordError, setPasswordError] = useState("");
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: SubmitEvent<HTMLFormElement>) => {
    e.preventDefault();
    setEmailError("");
    setPasswordError("");
    setFormError("");
    setSubmitting(true);
    try {
      const nextSession = await signIn(email, password);
      onSignedIn(nextSession);
    } catch (err) {
      if (err instanceof ApiRequestError) {
        if (err.field === "email") {
          setEmailError(err.message);
        } else if (err.field === "password") {
          setPasswordError(err.message);
        } else {
          setFormError(err.message);
        }
      } else {
        setFormError("Unable to sign in. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="auth-wrap" data-screen-id="SCR-001">
      <section className="auth-card">
        <div className="auth-header">
          <div className="brand" style={{ marginBottom: "14px" }}>
            <BrandMark />
            <span>Personal To-Do</span>
          </div>
          <h1>Sign In</h1>
          <p>Access your personal tasks and deadline alerts.</p>
        </div>

        {bannerMessage ? (
          <div className="feedback" data-feedback="success" role="status">
            {bannerMessage}
          </div>
        ) : null}

        <div className="feedback" data-feedback="error" data-form-error role="alert">
          {formError}
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} noValidate>
          <div className="field">
            <label htmlFor="signin-email">Email</label>
            <input
              id="signin-email"
              name="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
              }}
              aria-invalid={emailError ? "true" : undefined}
            />
            <span className="field-error" data-field-error="email">
              {emailError}
            </span>
          </div>

          <div className="field">
            <label htmlFor="signin-password">Password</label>
            <input
              id="signin-password"
              name="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
              }}
              aria-invalid={passwordError ? "true" : undefined}
            />
            <span className="field-error" data-field-error="password">
              {passwordError}
            </span>
          </div>

          <div className="btn-row">
            <button
              type="submit"
              className="btn btn-primary"
              data-action="sign-in"
              disabled={submitting}
            >
              {submitting ? "Signing in..." : "Sign In"}
            </button>
            <button
              type="button"
              className="btn"
              data-action="go-sign-up"
              onClick={onGoSignUp}
            >
              Create an account
            </button>
          </div>
        </form>

        <div className="demo-strip">
          <p className="demo-strip-label">Pilot Demo Accounts</p>
          <div className="demo-btns">
            <button
              type="button"
              className="btn btn-sm"
              data-demo-account="user-a"
              onClick={() => {
                setEmail("alice@example.test");
                setPassword("PilotPass!123");
              }}
            >
              Fill Alice (User A)
            </button>
            <button
              type="button"
              className="btn btn-sm"
              data-demo-account="user-b"
              onClick={() => {
                setEmail("bob@example.test");
                setPassword("PilotPass!456");
              }}
            >
              Fill Bob (User B)
            </button>
          </div>
        </div>
      </section>
    </main>
  );
}

function SignUpScreen({
  onSuccess,
  onBack,
}: {
  onSuccess: () => void;
  onBack: () => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [emailError, setEmailError] = useState("");
  const [passwordError, setPasswordError] = useState("");
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: SubmitEvent<HTMLFormElement>) => {
    e.preventDefault();
    setEmailError("");
    setPasswordError("");
    setFormError("");
    setSubmitting(true);
    try {
      await signUp(email, password);
      onSuccess();
    } catch (err) {
      if (err instanceof ApiRequestError) {
        if (err.field === "email") {
          setEmailError(err.message);
        } else if (err.field === "password") {
          setPasswordError(err.message);
        } else {
          setFormError(err.message);
        }
      } else {
        setFormError("Unable to register account. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="auth-wrap" data-screen-id="SCR-002">
      <section className="auth-card">
        <div className="auth-header">
          <div className="brand" style={{ marginBottom: "14px" }}>
            <BrandMark />
            <span>Personal To-Do</span>
          </div>
          <h1>Create Account</h1>
          <p>Register a personal account with a unique email.</p>
        </div>

        <div className="feedback" data-feedback="error" data-form-error role="alert">
          {formError}
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} noValidate>
          <div className="field">
            <label htmlFor="signup-email">Email</label>
            <input
              id="signup-email"
              name="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
              }}
              aria-invalid={emailError ? "true" : undefined}
            />
            <span className="field-error" data-field-error="email">
              {emailError}
            </span>
          </div>

          <div className="field">
            <label htmlFor="signup-password">Password</label>
            <input
              id="signup-password"
              name="password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
              }}
              aria-invalid={passwordError ? "true" : undefined}
            />
            <span className="field-error" data-field-error="password">
              {passwordError}
            </span>
          </div>

          <div className="btn-row">
            <button
              type="submit"
              className="btn btn-primary"
              data-action="sign-up"
              disabled={submitting}
            >
              {submitting ? "Creating..." : "Sign Up"}
            </button>
            <button
              type="button"
              className="btn"
              data-action="back-sign-in"
              onClick={onBack}
            >
              Back to Sign In
            </button>
          </div>
        </form>
      </section>
    </main>
  );
}

function statusBadgeTone(
  status: TaskItem["status"],
): "neutral" | "warning" | "success" {
  if (status === "Overdue") {
    return "warning";
  }
  if (status === "Completed") {
    return "success";
  }
  return "neutral";
}

function MyTasksScreen({
  session,
  onSignedOut,
}: {
  session: AuthSession;
  onSignedOut: () => void;
}) {
  const [filter, setFilter] = useState<FilterStatus>("All");
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [unreadCount, setUnreadCount] = useState<number>(0);
  const [signOutError, setSignOutError] = useState<string>("");
  const [listActionError, setListActionError] = useState<string>("");

  const [editingTaskId, setEditingTaskId] = useState<string | null>(null);
  const [titleDraft, setTitleDraft] = useState<string>("");
  const [descriptionDraft, setDescriptionDraft] = useState<string>("");
  const [deadlineDraft, setDeadlineDraft] = useState<string>("");
  const [titleError, setTitleError] = useState<string>("");
  const [deadlineError, setDeadlineError] = useState<string>("");
  const [taskFormError, setTaskFormError] = useState<string>("");
  const [taskSuccessMessage, setTaskSuccessMessage] = useState<string>("");
  const [savingTask, setSavingTask] = useState<boolean>(false);

  const clearFormErrors = useCallback(() => {
    setTitleError("");
    setDeadlineError("");
    setTaskFormError("");
    setTaskSuccessMessage("");
  }, []);

  const openCreateForm = useCallback(() => {
    setEditingTaskId(null);
    setTitleDraft("");
    setDescriptionDraft("");
    setDeadlineDraft("");
    clearFormErrors();
  }, [clearFormErrors]);

  const openEditForm = useCallback(
    (task: TaskItem) => {
      setEditingTaskId(task.task_id);
      setTitleDraft(task.title);
      setDescriptionDraft(task.description ?? "");
      setDeadlineDraft(toLocalDatetimeInputValue(task.deadline_utc));
      clearFormErrors();
    },
    [clearFormErrors],
  );

  const refreshData = useCallback(async () => {
    const [taskData, notifData] = await Promise.all([
      fetchTasks(filter),
      fetchNotificationsShell(),
    ]);
    setTasks(taskData.tasks);
    setUnreadCount(notifData.unread_count);
  }, [filter]);

  useEffect(() => {
    let cancelled = false;
    const runPoll = async () => {
      try {
        const [taskData, notifData] = await Promise.all([
          fetchTasks(filter),
          fetchNotificationsShell(),
        ]);
        if (!cancelled) {
          setTasks(taskData.tasks);
          setUnreadCount(notifData.unread_count);
        }
      } catch (err) {
        if (!cancelled && err instanceof ApiRequestError && err.status === 401) {
          onSignedOut();
        }
      }
    };
    const initialTimer = window.setTimeout(() => {
      void runPoll();
    }, 0);
    const timer = window.setInterval(() => {
      void runPoll();
    }, 2000);
    return () => {
      cancelled = true;
      window.clearTimeout(initialTimer);
      window.clearInterval(timer);
    };
  }, [filter, onSignedOut]);

  const handleTaskSubmit = async (e: SubmitEvent<HTMLFormElement>) => {
    e.preventDefault();
    clearFormErrors();
    setSavingTask(true);
    try {
      const deadlineUtc = localInputToUtcIso(deadlineDraft);
      const payload = {
        title: titleDraft,
        description: descriptionDraft.trim() ? descriptionDraft : null,
        deadline_utc: deadlineUtc,
      };
      if (editingTaskId !== null) {
        await updateTask(editingTaskId, payload);
        setEditingTaskId(null);
        setTitleDraft("");
        setDescriptionDraft("");
        setDeadlineDraft("");
        setTaskSuccessMessage("Task updated.");
      } else {
        await createTask(payload);
        setTitleDraft("");
        setDescriptionDraft("");
        setDeadlineDraft("");
        setTaskSuccessMessage("Task created.");
      }
      await refreshData();
    } catch (err) {
      if (err instanceof ApiRequestError) {
        if (err.status === 401) {
          onSignedOut();
          return;
        }
        if (err.field === "title") {
          setTitleError(err.message);
        } else if (err.field === "deadline") {
          setDeadlineError(err.message);
        } else {
          setTaskFormError(err.message);
        }
      } else {
        setTaskFormError("Unable to save task. Please try again.");
      }
    } finally {
      setSavingTask(false);
    }
  };

  const handleCompleteTask = async (taskId: string) => {
    setListActionError("");
    try {
      await completeTask(taskId);
      if (editingTaskId === taskId) {
        openCreateForm();
      }
      setTaskSuccessMessage("Task completed.");
      await refreshData();
    } catch (err) {
      if (err instanceof ApiRequestError) {
        if (err.status === 401) {
          onSignedOut();
          return;
        }
        setListActionError(err.message);
      } else {
        setListActionError("Unable to complete task. Please try again.");
      }
    }
  };

  const handleDeleteTask = async (taskId: string) => {
    setListActionError("");
    try {
      await deleteTask(taskId);
      if (editingTaskId === taskId) {
        openCreateForm();
      }
      setTaskSuccessMessage("Task deleted.");
      await refreshData();
    } catch (err) {
      if (err instanceof ApiRequestError) {
        if (err.status === 401) {
          onSignedOut();
          return;
        }
        setListActionError(err.message);
      } else {
        setListActionError("Unable to delete task. Please try again.");
      }
    }
  };

  const handleSignOutClick = async () => {
    setSignOutError("");
    try {
      await signOut();
      openCreateForm();
      setTasks([]);
      onSignedOut();
    } catch (err) {
      if (err instanceof ApiRequestError) {
        setSignOutError(err.message);
      } else {
        setSignOutError("Unable to sign out. Please try again.");
      }
    }
  };

  return (
    <div data-screen-id="SCR-003">
      <header className="app-header">
        <nav className="primary-nav" data-primary-nav aria-label="Primary">
          <div className="brand">
            <BrandMark />
            <span>Personal To-Do</span>
          </div>
          <div className="nav-right">
            <span className="nav-account">{session.email}</span>
            <button
              type="button"
              className="btn btn-sm"
              data-action="sign-out"
              onClick={() => void handleSignOutClick()}
            >
              Sign Out
            </button>
          </div>
        </nav>
      </header>

      <main className="workspace">
        <div className="workspace-head">
          <div>
            <h1>My Tasks</h1>
            <p className="workspace-sub">Personal task ledger and deadline alerts.</p>
          </div>
          <button
            type="button"
            className="btn btn-primary"
            data-action="open-create-task"
            onClick={openCreateForm}
          >
            New Task
          </button>
        </div>

        {signOutError ? (
          <div className="feedback" data-feedback="error" role="alert">
            {signOutError}
          </div>
        ) : null}

        <div className="workspace-grid">
          <section className="panel" aria-label="Task list">
            <div className="panel-head">
              <h2>Tasks</h2>
            </div>
            {listActionError ? (
              <div className="feedback" data-feedback="error" role="alert">
                {listActionError}
              </div>
            ) : null}
            <div className="filter-bar" role="group" aria-label="Filter tasks">
              {(["All", "Open", "Overdue", "Completed"] as const).map(
                (statusOption) => (
                  <button
                    key={statusOption}
                    type="button"
                    className="filter-btn"
                    data-filter={statusOption}
                    aria-pressed={filter === statusOption}
                    onClick={() => {
                      setFilter(statusOption);
                    }}
                  >
                    {statusOption}
                  </button>
                ),
              )}
            </div>
            <div data-task-list>
              {tasks.length === 0 ? (
                <div className="empty-state" data-empty-tasks>
                  <strong>No tasks yet</strong>
                  <p>Your personal task list is empty.</p>
                </div>
              ) : (
                <ul className="task-list">
                  {tasks.map((task) => (
                    <li
                      key={task.task_id}
                      className={`task-row${editingTaskId === task.task_id ? " is-editing" : ""}`}
                      data-task-id={task.task_id}
                      data-task-title={task.title}
                    >
                      <div className="task-row-top">
                        <div>
                          <div className="task-title" data-task-title>
                            {task.title}
                          </div>
                          {task.description ? (
                            <p className="task-desc" data-task-description>
                              {task.description}
                            </p>
                          ) : null}
                        </div>
                        <span
                          className="badge"
                          data-task-status
                          data-tone={statusBadgeTone(task.status)}
                        >
                          {task.status}
                        </span>
                      </div>
                      <div className="task-meta">
                        <span className="task-deadline mono" data-task-deadline>
                          {formatLocalDeadline(task.deadline_utc)}
                        </span>
                        <div className="task-actions">
                          {task.status !== "Completed" ? (
                            <>
                              <button
                                type="button"
                                className="btn btn-sm"
                                data-action="edit"
                                onClick={() => {
                                  openEditForm(task);
                                }}
                              >
                                Edit
                              </button>
                              <button
                                type="button"
                                className="btn btn-sm"
                                data-action="complete"
                                onClick={() => void handleCompleteTask(task.task_id)}
                              >
                                Complete
                              </button>
                            </>
                          ) : null}
                          <button
                            type="button"
                            className="btn btn-sm btn-danger"
                            data-action="delete"
                            onClick={() => void handleDeleteTask(task.task_id)}
                          >
                            Delete
                          </button>
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </section>

          <div className="stack-right">
            <section
              className="panel"
              aria-label="Task form"
              data-editing-task-id={editingTaskId ?? undefined}
            >
              <div className="panel-head">
                <h2>{editingTaskId !== null ? "Edit Task" : "Create Task"}</h2>
              </div>

              {taskSuccessMessage ? (
                <div className="feedback" data-feedback="success" role="status">
                  {taskSuccessMessage}
                </div>
              ) : null}

              <div
                className="feedback"
                data-feedback="error"
                data-form-error
                role="alert"
              >
                {taskFormError}
              </div>

              <form onSubmit={(e) => void handleTaskSubmit(e)} noValidate>
                <div className="field">
                  <label htmlFor="task-title">Title</label>
                  <input
                    id="task-title"
                    name="title"
                    type="text"
                    value={titleDraft}
                    onChange={(e) => {
                      setTitleDraft(e.target.value);
                    }}
                    aria-invalid={titleError ? "true" : undefined}
                  />
                  <span className="field-error" data-field-error="title">
                    {titleError}
                  </span>
                </div>

                <div className="field">
                  <label htmlFor="task-description">Description</label>
                  <textarea
                    id="task-description"
                    name="description"
                    rows={3}
                    value={descriptionDraft}
                    onChange={(e) => {
                      setDescriptionDraft(e.target.value);
                    }}
                  />
                </div>

                <div className="field">
                  <label htmlFor="task-deadline">Deadline (Local Time)</label>
                  <input
                    id="task-deadline"
                    name="deadline"
                    type="datetime-local"
                    step="1"
                    value={deadlineDraft}
                    onChange={(e) => {
                      setDeadlineDraft(e.target.value);
                    }}
                    aria-invalid={deadlineError ? "true" : undefined}
                  />
                  <span className="field-error" data-field-error="deadline">
                    {deadlineError}
                  </span>
                </div>

                <div className="btn-row">
                  <button
                    type="submit"
                    className="btn btn-primary"
                    data-action="save-task"
                    disabled={savingTask}
                  >
                    {savingTask ? "Saving..." : "Save Task"}
                  </button>
                  {editingTaskId !== null ? (
                    <button type="button" className="btn" onClick={openCreateForm}>
                      Cancel
                    </button>
                  ) : null}
                </div>
              </form>
            </section>

            <aside
              className="panel-rail"
              data-notifications-panel
              aria-label="Deadline alerts"
            >
              <div className="panel-head">
                <h2>Deadline Alerts</h2>
                <span className="unread-pill">
                  Unread:{" "}
                  <span className="mono" data-unread-count>
                    {String(unreadCount)}
                  </span>
                </span>
              </div>
              <div className="empty-state" data-empty-notifications>
                <strong>No alerts</strong>
                <p>You have no overdue deadline notifications.</p>
              </div>
            </aside>
          </div>
        </div>
      </main>
    </div>
  );
}
