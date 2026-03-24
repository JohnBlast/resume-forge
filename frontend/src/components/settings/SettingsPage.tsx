import { useState, useEffect } from "react";
import { useSearchParams } from "react-router-dom";
import { User, FileText, Layers, Cpu, Cloud, MessageSquare } from "lucide-react";
import ProfileSettings from "./ProfileSettings";
import StaticPromptEditor from "./StaticPromptEditor";
import FewShotEditor from "./FewShotEditor";
import ModelConfigEditor from "./ModelConfigEditor";
import GoogleDocsIntegration from "./GoogleDocsIntegration";
import ToneSettingsEditor from "./ToneSettingsEditor";

const TABS = [
  { id: "profile", label: "Profile", icon: User },
  { id: "static-prompt", label: "Static Prompt", icon: FileText },
  { id: "few-shot", label: "Few-Shot Examples", icon: Layers },
  { id: "qa-tone", label: "Q&A Tone", icon: MessageSquare },
  { id: "integrations", label: "Integrations", icon: Cloud },
  { id: "model-config", label: "Model Config", icon: Cpu },
] as const;

type TabId = (typeof TABS)[number]["id"];

export default function SettingsPage() {
  const [searchParams] = useSearchParams();
  const [activeTab, setActiveTab] = useState<TabId>("profile");

  useEffect(() => {
    const t = searchParams.get("tab");
    if (t === "qa-tone") setActiveTab("qa-tone");
  }, [searchParams]);

  return (
    <div className="flex flex-col md:flex-row gap-6 md:gap-8">
      <nav className="md:w-48 flex-shrink-0">
        <ul className="flex md:flex-col gap-1 overflow-x-auto pb-2 md:pb-0 -mx-2 px-2 md:mx-0 md:px-0">
          {TABS.map(({ id, label, icon: Icon }) => (
            <li key={id}>
              <button
                onClick={() => setActiveTab(id)}
                className={`whitespace-nowrap w-full flex items-center gap-2 px-4 py-2 rounded-xl text-left transition-colors text-sm ${
                  activeTab === id
                    ? "bg-primary text-white"
                    : "hover:bg-surface-container-low"
                }`}
              >
                <Icon className="w-4 h-4 flex-shrink-0" />
                <span className="hidden md:inline">{label}</span>
                <span className="md:hidden">{label}</span>
              </button>
            </li>
          ))}
        </ul>
      </nav>
      <div className="flex-1 min-w-0">
        {activeTab === "profile" && <ProfileSettings />}
        {activeTab === "static-prompt" && <StaticPromptEditor />}
        {activeTab === "few-shot" && <FewShotEditor />}
        {activeTab === "qa-tone" && <ToneSettingsEditor />}
        {activeTab === "integrations" && <GoogleDocsIntegration />}
        {activeTab === "model-config" && <ModelConfigEditor />}
      </div>
    </div>
  );
}
