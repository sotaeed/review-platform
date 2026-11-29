import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function Navbar() {
  const { user, isModerator, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  return (
    <header className="navbar">
      <div className="navbar-inner">
        <Link to="/" className="brand">
          ReviewPlatform
        </Link>

        <nav className="nav-links">
          <Link to="/">Каталог</Link>
          {isModerator && <Link to="/moderation">Модерація</Link>}

          {user ? (
            <>
              <span className="muted">
                {user.username}
                {user.role !== "USER" && (
                  <>
                    {" "}
                    <span className="badge">{user.role}</span>
                  </>
                )}
                {user.is_blocked && (
                  <>
                    {" "}
                    <span className="badge badge-danger">Заблоковано</span>
                  </>
                )}
              </span>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={handleLogout}
              >
                Вийти
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="btn btn-secondary btn-sm">
                Увійти
              </Link>
              <Link to="/register" className="btn btn-sm">
                Реєстрація
              </Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
