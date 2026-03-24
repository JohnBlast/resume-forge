import { formatRelativeTime } from "@/utils/formatDate";
import type { VersionSummary } from "@/types";

interface Props {
  appId: string;
  versions: VersionSummary[];
  currentVersionId: string | null;
  onVersionSelect?: (versionId: string) => void;
}

export default function VersionHistory({
  versions,
  currentVersionId,
  onVersionSelect,
}: Props) {
  if (versions.length === 0) {
    return (
      <div className="space-y-2">
        <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider">
          Versions
        </h3>
        <p className="text-sm text-on-surface-variant">No versions yet.</p>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider">
        Versions
      </h3>
      <ul className="space-y-1 max-h-48 overflow-y-auto">
        {versions.map((v) => (
          <li
            key={v.version_id}
            onClick={() => onVersionSelect?.(v.version_id)}
            className={`text-sm py-2 px-3 rounded-lg cursor-pointer transition-colors ${
              v.version_id === currentVersionId
                ? "bg-primary/15 text-primary font-medium"
                : "hover:bg-surface-container"
            }`}
          >
            <span className="font-mono">v{v.version_number}</span>
            <span className="mx-1">·</span>
            <span className="text-outline">{v.trigger}</span>
            <span className="mx-1">·</span>
            <span className="text-[10px]">{formatRelativeTime(v.created_at)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
