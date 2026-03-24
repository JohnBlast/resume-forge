import { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { LayoutDashboard, FileText, Lightbulb, Settings, Sparkles, RotateCcw, ChevronDown } from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { cn } from "@/utils/cn";
import { useProfile } from "@/hooks/useProfile";
import { seedApi } from "@/api";

const navItems = [
  { to: "/", icon: LayoutDashboard, label: "Applications" },
  { to: "/bullet-bank", icon: FileText, label: "Bullet Bank" },
  { to: "/skills-bank", icon: Lightbulb, label: "Skills Bank" },
  { to: "/settings", icon: Settings, label: "Settings" },
];

export default function Sidebar({ collapsed }: { collapsed: boolean }) {
  const { data: profile } = useProfile();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [switcherOpen, setSwitcherOpen] = useState(false);

  const resetAndSeed = useMutation({
    mutationFn: () => seedApi.resetAndSeed(),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["profile"] });
      queryClient.invalidateQueries({ queryKey: ["applications"] });
      queryClient.invalidateQueries({ queryKey: ["bulletBank"] });
      queryClient.invalidateQueries({ queryKey: ["skillsBank"] });
      toast.success("Demo profile loaded. Redirecting to Applications…");
      if (data.application_id) {
        navigate(`/applications/${data.application_id}`);
      } else {
        navigate("/");
      }
    },
    onError: (e: Error) => toast.error(e.message),
  });

  return (
    <aside
      className={cn(
        "bg-[#1e293b] flex flex-col transition-all duration-200",
        collapsed ? "w-16" : "w-64"
      )}
    >
      <div className="p-4 flex items-center gap-3 min-h-[4rem]">
        <div className="w-10 h-10 rounded-lg bg-primary flex items-center justify-center flex-shrink-0">
          <Sparkles className="w-5 h-5 text-white" />
        </div>
        {!collapsed && (
          <div className="min-w-0">
            <span className="text-white font-extrabold tracking-wide uppercase text-xs block leading-tight">
              ResumeForge
            </span>
            <span className="text-slate-400 text-[10px] font-medium">Career coach</span>
          </div>
        )}
      </div>
      <nav className="flex-1 py-2">
        {navItems.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            title={collapsed ? label : undefined}
            className={({ isActive }) =>
              cn(
                "py-3 flex items-center gap-3 transition-all duration-200 relative",
                collapsed ? "px-0 justify-center" : "px-6",
                isActive
                  ? "bg-blue-600/15 text-white border-l-4 border-blue-500"
                  : "text-slate-400 hover:text-slate-100 hover:bg-slate-800"
              )
            }
          >
            <Icon className="w-5 h-5 flex-shrink-0" />
            {!collapsed && <span>{label}</span>}
          </NavLink>
        ))}
      </nav>

      {!collapsed && (
        <div className="p-3 border-t border-slate-700/50">
          <button
            type="button"
            onClick={() => setSwitcherOpen((o) => !o)}
            className="w-full flex items-center justify-between gap-2 py-2 px-3 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-slate-800 transition-colors text-left"
          >
            <span className="text-[11px] font-medium truncate">
              {profile?.full_name ?? "No profile"}
            </span>
            <ChevronDown className={cn("w-4 h-4 flex-shrink-0 transition-transform", switcherOpen && "rotate-180")} />
          </button>
          {switcherOpen && (
            <div className="mt-1 space-y-1">
              <button
                type="button"
                onClick={() => {
                  setSwitcherOpen(false);
                  resetAndSeed.mutate();
                }}
                disabled={resetAndSeed.isPending}
                className="w-full flex items-center gap-2 py-2 px-3 rounded-lg text-[11px] text-amber-300 hover:bg-slate-800 hover:text-amber-200 transition-colors disabled:opacity-50"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                {resetAndSeed.isPending ? "Loading…" : "Reset & load demo profile"}
              </button>
            </div>
          )}
        </div>
      )}
    </aside>
  );
}
