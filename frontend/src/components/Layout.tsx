import {
  BarChart3,
  BookOpen,
  Layers,
  LayoutDashboard,
  MessagesSquare,
  Settings,
  type LucideIcon,
} from "lucide-react";
import { useMemo } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { api } from "../api/client";
import { CategoriesContext } from "../lib/categories";
import { PreferencesProvider } from "../lib/preferences";
import { useAsync } from "../lib/useAsync";
import { HealthBanner } from "./HealthBanner";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
}

const NAV: NavItem[] = [
  { to: "/", label: "Início", icon: LayoutDashboard, end: true },
  { to: "/practice", label: "Conversar", icon: MessagesSquare },
  { to: "/lessons", label: "Lições", icon: BookOpen },
  { to: "/review", label: "Revisão", icon: Layers },
  { to: "/progress", label: "Progresso", icon: BarChart3 },
];

export function Layout() {
  const [categories] = useAsync(() => api.errorCategories(), []);
  const [health] = useAsync(() => api.health(), []);
  const [speech] = useAsync(() => api.speech(), []);
  const byId = useMemo(
    () => new Map(categories.status === "ready" ? categories.data.map((c) => [c.id, c]) : []),
    [categories],
  );

  return (
    <PreferencesProvider speech={speech.status === "ready" ? speech.data : null}>
      <CategoriesContext.Provider value={byId}>
        <a className="skip-link" href="#main">
          Pular para o conteúdo
        </a>
        <div className="app">
          <aside className="rail" aria-label="Navegação">
            <NavLink to="/" className="rail-logo" aria-label="Conversa, início">
              <span aria-hidden="true">C</span>
            </NavLink>
            <nav className="rail-nav" aria-label="Principal">
              {NAV.map((item) => (
                <RailLink key={item.to} {...item} />
              ))}
            </nav>
            <div className="rail-bottom">
              <RailLink to="/settings" label="Ajustes" icon={Settings} />
              <ModelStatus
                label={health.status === "ready" ? shortModel(health.data.llm.model) : "…"}
                state={
                  health.status === "loading"
                    ? "loading"
                    : health.status === "ready" && health.data.status === "ok"
                      ? "ok"
                      : "down"
                }
                title={
                  health.status === "ready"
                    ? `${health.data.llm.provider} · ${health.data.llm.model}`
                    : "Verificando o modelo…"
                }
              />
            </div>
          </aside>
          <div className="app-main">
            <HealthBanner state={health} />
            <main id="main" className="container">
              <Outlet />
            </main>
          </div>
        </div>
      </CategoriesContext.Provider>
    </PreferencesProvider>
  );
}

function RailLink({ to, label, icon: Icon, end }: NavItem) {
  return (
    <NavLink to={to} end={end} className="rail-link">
      <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
      <span>{label}</span>
    </NavLink>
  );
}

function ModelStatus({
  label,
  state,
  title,
}: {
  label: string;
  state: "ok" | "down" | "loading";
  title: string;
}) {
  return (
    <div className="rail-model" title={title}>
      <span className={`status-dot status-${state}`} aria-hidden="true" />
      <span className="rail-model-name">{label}</span>
      <span className="sr-only">
        Modelo: {title} ({state === "ok" ? "disponível" : "indisponível"})
      </span>
    </div>
  );
}

/** "claude-code:opus" → "opus", "gemma3:4b" → "gemma3:4b", demo → "demo". */
function shortModel(model: string): string {
  if (model.startsWith("demo")) return "demo";
  return model.replace(/^claude-code:/, "");
}
