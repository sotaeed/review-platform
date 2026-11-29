import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { extractErrorMessage, moderationApi } from "../api/clients";
import { useAuth } from "../context/AuthContext";

export default function ModerationPage() {
  const { isModerator } = useAuth();
  const [complaints, setComplaints] = useState([]);
  const [statusFilter, setStatusFilter] = useState("PENDING");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadComplaints = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await moderationApi.listComplaints(statusFilter || undefined);
      setComplaints(data);
    } catch (err) {
      setError(extractErrorMessage(err, "Не вдалося завантажити скарги."));
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    if (isModerator) {
      loadComplaints();
    } else {
      setLoading(false);
    }
  }, [isModerator, loadComplaints]);

  if (!isModerator) {
    return (
      <div className="card">
        <h1>Доступ обмежено</h1>
        <p className="muted">
          Панель модерації доступна лише модераторам та адміністраторам.
        </p>
        <Link to="/" className="btn btn-secondary">
          На головну
        </Link>
      </div>
    );
  }

  const handleResolve = async (complaintId, action) => {
    setError("");
    setNotice("");
    try {
      await moderationApi.resolveComplaint(complaintId, action);
      setNotice(
        action === "HIDE_REVIEW"
          ? "Відгук приховано, рейтинг об'єкта перераховано."
          : "Скаргу відхилено."
      );
      await loadComplaints();
    } catch (err) {
      setError(extractErrorMessage(err, "Не вдалося опрацювати скаргу."));
    }
  };

  const handleToggleBlock = async (userId, currentlyBlocked) => {
    setError("");
    setNotice("");
    try {
      await moderationApi.setUserBlocked(userId, !currentlyBlocked);
      setNotice(
        !currentlyBlocked
          ? "Користувача заблоковано."
          : "Користувача розблоковано."
      );
      await loadComplaints();
    } catch (err) {
      setError(extractErrorMessage(err, "Не вдалося змінити статус блокування."));
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Панель модерації</h1>
          <p className="muted" style={{ margin: 0 }}>
            Розгляд скарг на відгуки та блокування порушників.
          </p>
        </div>

        <select
          style={{ width: "auto" }}
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="PENDING">Очікують розгляду</option>
          <option value="RESOLVED">Задоволені</option>
          <option value="REJECTED">Відхилені</option>
          <option value="">Усі</option>
        </select>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      {loading ? (
        <p className="muted">Завантаження скарг...</p>
      ) : complaints.length === 0 ? (
        <div className="card">
          <p className="muted" style={{ margin: 0 }}>
            Скарг у цій категорії немає.
          </p>
        </div>
      ) : (
        <div className="review-list">
          {complaints.map((c) => (
            <article key={c.id} className="card">
              <div className="space-between">
                <div>
                  <strong>Скарга #{c.id}</strong> —{" "}
                  <Link to={`/objects/${c.object_id}`}>{c.object_name}</Link>
                </div>
                <span
                  className={`badge ${
                    c.status === "PENDING"
                      ? "badge-warn"
                      : c.status === "RESOLVED"
                      ? "badge-success"
                      : ""
                  }`}
                >
                  {c.status}
                </span>
              </div>

              <p style={{ margin: "0.5rem 0" }}>
                <strong>Причина:</strong> {c.reason}
              </p>
              <p className="muted" style={{ margin: "0.25rem 0" }}>
                Відгук користувача <strong>{c.review_author_username}</strong>{" "}
                (★ {c.review_rating}/5, статус: {c.review_status}): «{c.review_text}»
              </p>
              <small className="muted">
                Подав: {c.reporter_username} •{" "}
                {new Date(c.created_at).toLocaleString("uk-UA")}
              </small>

              <div className="row" style={{ marginTop: "0.85rem" }}>
                {c.status === "PENDING" && (
                  <>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      onClick={() => handleResolve(c.id, "HIDE_REVIEW")}
                    >
                      Приховати відгук
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => handleResolve(c.id, "REJECT")}
                    >
                      Відхилити скаргу
                    </button>
                  </>
                )}
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() =>
                    handleToggleBlock(
                      c.review_author_id,
                      c.review_author_is_blocked
                    )
                  }
                >
                  {c.review_author_is_blocked
                    ? "Розблокувати автора"
                    : "Заблокувати автора"}
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
