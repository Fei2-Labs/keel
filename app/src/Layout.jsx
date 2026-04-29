import { NavLink } from "react-router-dom";
import { LayoutDashboard, MessageSquare, FolderKanban, FileOutput, Brain, Settings, ChevronLeft, ChevronRight, Puzzle } from "lucide-react";
import { useState } from "react";

const NAV = [
  { to: "/", icon: LayoutDashboard, label: "Dashboard" },
  { to: "/chat", icon: MessageSquare, label: "Chat" },
  { to: "/projects", icon: FolderKanban, label: "Projects" },
  { to: "/artifacts", icon: FileOutput, label: "Artifacts" },
  { to: "/memory", icon: Brain, label: "Memory" },
  { to: "/skills", icon: Puzzle, label: "Skills" },
  { to: "/settings", icon: Settings, label: "Settings" },
];

export default function Layout({ children }) {
  const [collapsed, setCollapsed] = useState(false);
  return (
    <div className="flex h-screen overflow-hidden">
      <aside className={`${collapsed ? "w-16" : "w-56"} bg-surface border-r border-border flex flex-col shrink-0`}>
        <div className="h-14 flex items-center px-4 border-b border-border gap-2">
          {!collapsed && <span className="font-semibold text-primary text-sm tracking-tight">Keel</span>}
          <button onClick={() => setCollapsed(!collapsed)} className="ml-auto p-1 rounded hover:bg-bg cursor-pointer">
            {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
          </button>
        </div>
        <nav className="flex-1 py-2 space-y-0.5 px-2">
          {NAV.map(({ to, icon: Icon, label }) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2 rounded-lg text-sm cursor-pointer ${isActive ? "bg-primary/10 text-primary font-medium" : "text-text-muted hover:bg-bg hover:text-text"}`
            }>
              <Icon size={18} />
              {!collapsed && label}
            </NavLink>
          ))}
        </nav>
        <div className="p-3 border-t border-border text-xs text-text-muted">
          {!collapsed && "v0.1.0"}
        </div>
      </aside>
      <main className="flex-1 overflow-auto">{children}</main>
    </div>
  );
}
