import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  catalogApi,
  extractErrorMessage,
  moderationApi,
  reviewsApi,
} from "../api/clients";
import { useAuth } from "../context/AuthContext";

export default function ObjectPage() {
  const { id } = useParams();
  const { user, isModerator } = useAuth();

  const [item, setItem] = useState(null);
  const [reviews, setReviews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Review form state
  const [rating, setRating] = useState(5);
  const [text, setText] = useState("");
  const [editingReviewId, setEditingReviewId] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  // Complaint inline form state
  const [complaintReviewId, setComplaintReviewId] = useState(null);
  const [complaintReason, setComplaintReason] = useState("");

  const loadData = useCallback(async () => {
    setError("");
    try {
      const [objData, reviewsData] = await Promise.all([
        catalogApi.getObject(id),
        reviewsApi.listByObject(id),
      ]);
      setItem(objData);
      setReviews(reviewsData);
    } catch (err) {
      setError(extractErrorMessage(err, "Не вдалося завантажити об'єкт."));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    setLoading(true);
    loadData();
  }, [loadData]);

  const myReview = user
    ? reviews.find((rev) => rev.author_id === user.id)
    : null;

  const handleReviewSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    setSubmitting(true);

    try {
      if (editingReviewId) {
        await reviewsApi.update(editingReviewId, {
          rating: Number(rating),
          text: text.trim(),
        });
        setNotice("Відгук оновлено, рейтинг перераховано.");
        setEditingReviewId(null);
      } else {
        await reviewsApi.create(id, {
          rating: Number(rating),
          text: text.trim(),
        });
        setNotice("Відгук опубліковано, рейтинг перераховано.");
      }
      setRating(5);
      setText("");
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err, "Не вдалося зберегти відгук."));
    } finally {
      setSubmitting(false);
    }
  };

  const startEdit = (review) => {
    setEditingReviewId(review.id);
    setRating(review.rating);
    setText(review.text);
    setNotice("");
    setError("");
  };

  const handleDeleteReview = async (reviewId) => {
    setError("");
    setNotice("");
    try {
      await reviewsApi.remove(reviewId);
      setNotice("Відгук видалено, рейтинг перераховано.");
      if (editingReviewId === reviewId) {
        setEditingReviewId(null);
        setText("");
      }
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err, "Не вдалося видалити відгук."));
    }
  };

  const handleComplaintSubmit = async (e, reviewId) => {
    e.preventDefault();
    setError("");
    setNotice("");
    try {
      await moderationApi.createComplaint({
        review_id: reviewId,
        reason: complaintReason.trim(),
      });
      setComplaintReviewId(null);
      setComplaintReason("");
      setNotice("Скаргу надіслано модераторам на розгляд.");
    } catch (err) {
      setError(extractErrorMessage(err, "Не вдалося подати скаргу."));
    }
  };

  if (loading) {
    return <p className="muted">Завантаження...</p>;
  }

  if (!item) {
    return (
      <div className="card">
        <p className="alert alert-error">{error || "Об'єкт не знайдено."}</p>
        <Link to="/" className="btn btn-secondary">
          Повернутися до каталогу
        </Link>
      </div>
    );
  }

  return (
    <div>
      <p style={{ marginTop: 0 }}>
        <Link to="/">← До каталогу</Link>
      </p>

      <section className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="space-between">
          <span className="badge">{item.category?.name}</span>
          <span className="rating-pill" style={{ fontSize: "1.15rem" }}>
            ★ {Number(item.average_rating).toFixed(2)} ({item.reviews_count}{" "}
            відг.)
          </span>
        </div>

        <h1 style={{ margin: "0.5rem 0" }}>{item.name}</h1>
        <p>{item.description}</p>
        {item.location_or_url && (
          <p className="muted" style={{ marginBottom: 0 }}>
            Контакт / локація: {item.location_or_url}
          </p>
        )}
      </section>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      <section className="card" style={{ marginBottom: "1.25rem" }}>
        <h2 style={{ marginTop: 0 }}>
          {editingReviewId ? "Редагувати відгук" : "Залишити відгук"}
        </h2>

        {!user ? (
          <p className="muted" style={{ marginBottom: 0 }}>
            Щоб залишити відгук, <Link to="/login">увійдіть</Link> або{" "}
            <Link to="/register">зареєструйтеся</Link>.
          </p>
        ) : user.is_blocked ? (
          <div className="alert alert-warn" style={{ marginBottom: 0 }}>
            Ваш обліковий запис заблоковано модератором — публікація відгуків
            недоступна.
          </div>
        ) : myReview && !editingReviewId ? (
          <div className="space-between">
            <span className="muted">
              Ви вже залишили відгук на цей об&apos;єкт (★ {myReview.rating}/5).
            </span>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => startEdit(myReview)}
            >
              Редагувати свій відгук
            </button>
          </div>
        ) : (
          <form onSubmit={handleReviewSubmit}>
            <div className="form-group">
              <label htmlFor="review-rating">Оцінка (1–5)</label>
              <select
                id="review-rating"
                value={rating}
                onChange={(e) => setRating(Number(e.target.value))}
              >
                <option value={5}>5 — Відмінно</option>
                <option value={4}>4 — Добре</option>
                <option value={3}>3 — Задовільно</option>
                <option value={2}>2 — Погано</option>
                <option value={1}>1 — Жахливо</option>
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="review-text">Коментар</label>
              <textarea
                id="review-text"
                rows={3}
                placeholder="Поділіться враженнями..."
                value={text}
                onChange={(e) => setText(e.target.value)}
                required
              />
            </div>

            <div className="row">
              <button type="submit" className="btn" disabled={submitting}>
                {submitting
                  ? "Збереження..."
                  : editingReviewId
                  ? "Зберегти зміни"
                  : "Опублікувати відгук"}
              </button>
              {editingReviewId && (
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => {
                    setEditingReviewId(null);
                    setText("");
                    setRating(5);
                  }}
                >
                  Скасувати
                </button>
              )}
            </div>
          </form>
        )}
      </section>

      <section>
        <h2>Відгуки ({reviews.length})</h2>
        {reviews.length === 0 ? (
          <div className="card">
            <p className="muted" style={{ margin: 0 }}>
              Поки що немає відгуків. Будьте першим!
            </p>
          </div>
        ) : (
          <div className="review-list">
            {reviews.map((rev) => {
              const isOwn = user && rev.author_id === user.id;
              return (
                <article key={rev.id} className="card">
                  <div className="space-between">
                    <div>
                      <strong>{rev.author_username}</strong>{" "}
                      <span className="rating-pill">★ {rev.rating}/5</span>
                    </div>
                    <small className="muted">
                      {new Date(rev.created_at).toLocaleString("uk-UA")}
                    </small>
                  </div>

                  <p style={{ margin: "0.65rem 0" }}>{rev.text}</p>

                  {user && !user.is_blocked && (
                    <div className="row">
                      {isOwn && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => startEdit(rev)}
                        >
                          Редагувати
                        </button>
                      )}
                      {(isOwn || isModerator) && (
                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          onClick={() => handleDeleteReview(rev.id)}
                        >
                          Видалити
                        </button>
                      )}
                      {!isOwn && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() =>
                            setComplaintReviewId(
                              complaintReviewId === rev.id ? null : rev.id
                            )
                          }
                        >
                          Поскаржитись
                        </button>
                      )}
                    </div>
                  )}

                  {complaintReviewId === rev.id && (
                    <form
                      onSubmit={(e) => handleComplaintSubmit(e, rev.id)}
                      style={{ marginTop: "0.75rem" }}
                    >
                      <div className="form-group">
                        <label htmlFor={`complaint-${rev.id}`}>
                          Причина скарги
                        </label>
                        <input
                          id={`complaint-${rev.id}`}
                          placeholder="Наприклад: спам, нецензурна лексика..."
                          value={complaintReason}
                          onChange={(e) => setComplaintReason(e.target.value)}
                          minLength={3}
                          required
                        />
                      </div>
                      <button type="submit" className="btn btn-danger btn-sm">
                        Надіслати скаргу
                      </button>
                    </form>
                  )}
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
