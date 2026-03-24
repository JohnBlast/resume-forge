import { useLocation, Link } from "react-router-dom";
import { ChevronRight } from "lucide-react";
import Sidebar from "./Sidebar";
import { useUIStore } from "@/stores/uiStore";
import { cn } from "@/utils/cn";

interface Breadcrumb {
  label: string;
  to?: string;
}

function getBreadcrumbs(pathname: string): Breadcrumb[] {
  if (pathname === "/") return [{ label: "Applications" }];
  if (pathname.startsWith("/bullet-bank")) return [{ label: "Bullet Bank" }];
  if (pathname.startsWith("/skills-bank")) return [{ label: "Skills Bank" }];
  if (pathname.startsWith("/settings")) return [{ label: "Settings" }];
  if (pathname.startsWith("/applications/")) {
    const crumbs: Breadcrumb[] = [{ label: "Applications", to: "/" }];
    const subpath = pathname.replace(/^\/applications\/[^/]+\/?/, "");
    if (subpath === "hr-review") {
      crumbs.push({ label: "HR Review" });
    } else if (subpath === "preview") {
      crumbs.push({ label: "Preview" });
    } else if (subpath === "qa") {
      crumbs.push({ label: "Q&A" });
    } else {
      crumbs.push({ label: "Resume Analysis" });
    }
    return crumbs;
  }
  return [{ label: "ResumeForge" }];
}

export default function AppShell({ children }: { children: React.ReactNode }) {
  const { pathname } = useLocation();
  const sidebarCollapsed = useUIStore((s) => s.sidebarCollapsed);
  const toggleSidebar = useUIStore((s) => s.toggleSidebar);
  const breadcrumbs = getBreadcrumbs(pathname);

  return (
    <div className="min-h-screen flex bg-surface">
      <Sidebar collapsed={sidebarCollapsed} />
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-10 bg-slate-50/80 backdrop-blur-md border-b border-outline-variant/20 px-6 py-3">
          <div className="flex items-center justify-between">
            <nav className="text-sm text-on-surface-variant flex items-center gap-1.5">
              {breadcrumbs.map((crumb, i) => (
                <span key={i} className="flex items-center gap-1.5">
                  {i > 0 && <ChevronRight className="w-3.5 h-3.5 text-outline" />}
                  {crumb.to ? (
                    <Link to={crumb.to} className="hover:text-primary transition-colors">
                      {crumb.label}
                    </Link>
                  ) : (
                    <span className="font-headline font-semibold text-on-surface">
                      {crumb.label}
                    </span>
                  )}
                </span>
              ))}
            </nav>
            <button
              onClick={toggleSidebar}
              className="p-2 rounded-lg hover:bg-surface-container-low text-on-surface-variant"
              aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            >
              <svg
                className={cn("w-5 h-5 transition-transform", sidebarCollapsed && "rotate-180")}
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M11 19l-7-7 7-7m8 14l-7-7 7-7"
                />
              </svg>
            </button>
          </div>
        </header>
        <main className="flex-1 overflow-auto p-6">{children}</main>
      </div>
    </div>
  );
}
