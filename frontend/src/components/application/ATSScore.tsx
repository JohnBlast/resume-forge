interface Props {
  score: number;
  size?: "sm" | "md";
}

export default function ATSScore({ score, size = "md" }: Props) {
  const pct = Math.min(100, Math.max(0, score));
  const color =
    pct < 50 ? "text-rose-500" : pct < 75 ? "text-amber-500" : "text-emerald-500";
  const dim = size === "sm" ? 36 : 48;

  return (
    <div className="relative" style={{ width: dim, height: dim }}>
      <svg
        className="-rotate-90"
        width={dim}
        height={dim}
        viewBox="0 0 36 36"
      >
        <path
          className="text-slate-200"
          stroke="currentColor"
          strokeWidth="3"
          fill="none"
          d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
        />
        <path
          className={color}
          stroke="currentColor"
          strokeWidth="3"
          strokeDasharray={`${pct}, 100`}
          fill="none"
          strokeLinecap="round"
          d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
        />
      </svg>
      <span
        className="absolute inset-0 flex items-center justify-center font-bold"
        style={{ fontSize: size === "sm" ? "10px" : "14px" }}
      >
        {score}
      </span>
    </div>
  );
}
