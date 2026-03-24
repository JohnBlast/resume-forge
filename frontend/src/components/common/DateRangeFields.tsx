import { Select } from "./Select";
import { MONTHS } from "@/utils/dateHelpers";

export interface DateRangeValue {
  startMonth: number | "";
  startYear: number | "";
  endMonth: number | "";
  endYear: number | "";
  endPresent: boolean;
}

const CURRENT_YEAR = new Date().getFullYear();
const YEAR_OPTIONS = Array.from({ length: 40 }, (_, i) => CURRENT_YEAR - 30 + i);

interface Props {
  value: DateRangeValue;
  onChange: (v: DateRangeValue) => void;
  className?: string;
  /** When true (e.g. Early career roles), start month is not required—year alone is enough. */
  startMonthOptional?: boolean;
}

export default function DateRangeFields({
  value,
  onChange,
  className = "",
  startMonthOptional = false,
}: Props) {
  const { startMonth, startYear, endMonth, endYear, endPresent } = value;

  return (
    <div className={`space-y-4 ${className}`}>
      <div>
        <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
          Start date{" "}
          {startMonthOptional ? (
            <span className="font-normal text-on-surface-variant normal-case">
              (year required, month optional)
            </span>
          ) : (
            <span className="text-error">*</span>
          )}
        </label>
        <div className="flex gap-2">
          <Select
            value={startMonth === "" ? "" : String(startMonth)}
            onChange={(v) =>
              onChange({ ...value, startMonth: v === "" ? "" : Number(v) })
            }
            options={[
              { value: "", label: startMonthOptional ? "Month (optional)" : "Month" },
              ...MONTHS.map((m) => ({ value: String(m.value), label: m.label })),
            ]}
            required={!startMonthOptional}
            size="sm"
            className="flex-1"
          />
          <Select
            value={startYear === "" ? "" : String(startYear)}
            onChange={(v) =>
              onChange({ ...value, startYear: v === "" ? "" : Number(v) })
            }
            options={[
              { value: "", label: "Year *" },
              ...YEAR_OPTIONS.map((y) => ({ value: String(y), label: String(y) })),
            ]}
            required
            size="sm"
            className="flex-1"
          />
        </div>
      </div>
      <div>
        <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
          End Date
        </label>
        <label className="flex items-center gap-2 mb-2">
          <input
            type="checkbox"
            checked={endPresent}
            onChange={(e) => onChange({ ...value, endPresent: e.target.checked })}
          />
          <span className="text-sm">Present</span>
        </label>
        {!endPresent && (
          <div className="flex gap-2">
            <Select
              value={endMonth === "" ? "" : String(endMonth)}
              onChange={(v) =>
                onChange({ ...value, endMonth: v === "" ? "" : Number(v) })
              }
              options={[
                { value: "", label: "Month" },
                ...MONTHS.map((m) => ({ value: String(m.value), label: m.label })),
              ]}
              size="sm"
              className="flex-1"
            />
            <Select
              value={endYear === "" ? "" : String(endYear)}
              onChange={(v) =>
                onChange({ ...value, endYear: v === "" ? "" : Number(v) })
              }
              options={[
                { value: "", label: "Year" },
                ...YEAR_OPTIONS.map((y) => ({ value: String(y), label: String(y) })),
              ]}
              size="sm"
              className="flex-1"
            />
          </div>
        )}
      </div>
    </div>
  );
}
