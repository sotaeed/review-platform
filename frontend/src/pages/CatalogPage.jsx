import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { catalogApi, extractErrorMessage } from "../api/clients";
import { useAuth } from "../context/AuthContext";

export default function CatalogPage() {
  const { user } = useAuth();

  const [categories, setCategories] = useState([]);
  const [objects, setObjects] = useState([]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [ordering, setOrdering] = useState("-rating");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Create object form state
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [newCategoryId, setNewCategoryId] = useState("");
  const [newLocation, setNewLocation] = useState("");
  const [createError, setCreateError] = useState("");
  const [creating, setCreating] = useState(false);

  const loadObjects = async (params) => {
    setLoading(true);
    setError("");
    try {
      const data = await catalogApi.getObjects(params);
      setObjects(data);
    } catch (err) {
      setError(extractErrorMessage(err, "Не вдалося завантажити каталог."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    catalogApi
      .getCategories()
      .then((cats) => {
        setCategories(cats);
        if (cats.length > 0) {
          setNewCategoryId(String(cats[0].id));
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      const params = { ordering };
      if (search.trim()) params.search = search.trim();
      if (category) params.category = category;
      loadObjects(params);
    }, 200);
    return () => clearTimeout(timer);
  }, [search, category, ordering]);

  const handleCreateObject = async (e) => {
    e.preventDefault();
    setCreateError("");
    setCreating(true);
    try {
      await catalogApi.createObject({
        name: newName.trim(),
        description: newDescription.trim(),
        category_id: Number(newCategoryId),
        location_or_url: newLocation.trim(),
      });
      setNewName("");
      setNewDescription("");
      setNewLocation("");
      setShowCreateForm(false);
      await loadObjects({
        ordering,
        ...(search.trim() ? { search: search.trim() } : {}),
        ...(category ? { category } : {}),
      });
    } catch (err) {
      setCreateError(extractErrorMessage(err, "Не вдалося додати об'єкт."));
    } finally {
      setCreating(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Каталог об&apos;єктів</h1>
          <p className="muted" style={{ margin: 0 }}>
            Оцінюйте заклади, товари, послуги та навчальні курси.
          </p>
        </div>

        {user && !user.is_blocked && (
          <button
            type="button"
            className="btn"
            onClick={() => setShowCreateForm((v) => !v)}
          >
            {showCreateForm ? "Скасувати" : "+ Додати об'єкт"}
          </button>
        )}
      </div>

      {showCreateForm && (
        <div className="card" style={{ marginBottom: "1.25rem" }}>
          <h2 style={{ marginTop: 0 }}>Новий об&apos;єкт каталогу</h2>
          {createError && <div className="alert alert-error">{createError}</div>}

          <form onSubmit={handleCreateObject}>
            <div className="form-group">
              <label htmlFor="obj-name">Назва</label>
              <input
                id="obj-name"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="obj-category">Категорія</label>
              <select
                id="obj-category"
                value={newCategoryId}
                onChange={(e) => setNewCategoryId(e.target.value)}
                required
              >
                {categories.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="obj-location">Адреса або сайт (необов&apos;язково)</label>
              <input
                id="obj-location"
                value={newLocation}
                onChange={(e) => setNewLocation(e.target.value)}
              />
            </div>

            <div className="form-group">
              <label htmlFor="obj-desc">Опис</label>
              <textarea
                id="obj-desc"
                rows={3}
                value={newDescription}
                onChange={(e) => setNewDescription(e.target.value)}
                required
              />
            </div>

            <button type="submit" className="btn" disabled={creating}>
              {creating ? "Збереження..." : "Створити об'єкт"}
            </button>
          </form>
        </div>
      )}

      <div className="filters-bar">
        <input
          type="search"
          placeholder="Пошук за назвою або описом..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />

        <select value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">Усі категорії</option>
          {categories.map((cat) => (
            <option key={cat.id} value={cat.slug}>
              {cat.name}
            </option>
          ))}
        </select>

        <select value={ordering} onChange={(e) => setOrdering(e.target.value)}>
          <option value="-rating">За рейтингом (вищі спочатку)</option>
          <option value="rating">За рейтингом (нижчі спочатку)</option>
          <option value="newest">Найновіші</option>
          <option value="reviews">За кількістю відгуків</option>
          <option value="name">За назвою (А–Я)</option>
        </select>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <p className="muted">Завантаження каталогу...</p>
      ) : objects.length === 0 ? (
        <div className="card">
          <p className="muted" style={{ margin: 0 }}>
            За вашим запитом об&apos;єктів не знайдено.
          </p>
        </div>
      ) : (
        <div className="grid">
          {objects.map((item) => (
            <article key={item.id} className="card object-card">
              <div>
                <div className="space-between">
                  <span className="badge">{item.category?.name}</span>
                  <span className="rating-pill">
                    ★ {Number(item.average_rating).toFixed(2)} ({item.reviews_count})
                  </span>
                </div>
                <h3>
                  <Link to={`/objects/${item.id}`}>{item.name}</Link>
                </h3>
                <p className="muted" style={{ margin: "0.35rem 0 0" }}>
                  {item.description.length > 120
                    ? `${item.description.slice(0, 120)}...`
                    : item.description}
                </p>
              </div>

              <div className="space-between">
                <small className="muted">{item.location_or_url || "—"}</small>
                <Link to={`/objects/${item.id}`} className="btn btn-secondary btn-sm">
                  Детальніше
                </Link>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
