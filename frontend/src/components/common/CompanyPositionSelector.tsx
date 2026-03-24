import DateRangeFields, { type DateRangeValue } from "./DateRangeFields";
import { Select } from "./Select";
import type { Position } from "@/hooks/useCompaniesAndPositions";

export const NEW_COMPANY = "__new_company__";
export const NEW_POSITION = "__new_position__";

export interface CompanyPositionValue {
  company: string;
  companyMode: "select" | "new";
  positionKey: string;
  positionMode: "select" | "new";
  jobTitle: string;
  dateRange: DateRangeValue;
}

interface Props {
  companies: string[];
  positionsByCompany: Map<string, Position[]>;
  value: CompanyPositionValue;
  onChange: (v: CompanyPositionValue) => void;
  className?: string;
  /** When true, start month is optional (Early career roles). */
  startMonthOptional?: boolean;
}

function positionToKey(p: Position): string {
  return `${p.jobTitle}::${p.dateLabel}`;
}

export default function CompanyPositionSelector({
  companies,
  positionsByCompany,
  value,
  onChange,
  className = "",
  startMonthOptional = false,
}: Props) {
  const positions = value.company ? positionsByCompany.get(value.company) ?? [] : [];

  const handleCompanyChange = (companyOrNew: string) => {
    if (companyOrNew === NEW_COMPANY) {
      onChange({
        ...value,
        companyMode: "new",
        company: "",
        positionKey: "",
        positionMode: "new",
        jobTitle: "",
        dateRange: {
          startMonth: "",
          startYear: "",
          endMonth: "",
          endYear: "",
          endPresent: true,
        },
      });
    } else {
      const positionsAtCompany = positionsByCompany.get(companyOrNew) ?? [];
      const firstPosition = positionsAtCompany[0];
      onChange({
        ...value,
        companyMode: "select",
        company: companyOrNew,
        positionKey: firstPosition ? positionToKey(firstPosition) : "",
        positionMode: positionsAtCompany.length > 0 ? "select" : "new",
        jobTitle: firstPosition?.jobTitle ?? "",
        dateRange: firstPosition
          ? {
              startMonth: firstPosition.startMonth ?? "",
              startYear: firstPosition.startYear ?? "",
              endMonth: firstPosition.endMonth ?? "",
              endYear: firstPosition.endYear ?? "",
              endPresent: firstPosition.endPresent,
            }
          : {
              startMonth: "",
              startYear: "",
              endMonth: "",
              endYear: "",
              endPresent: true,
            },
      });
    }
  };

  const handlePositionChange = (keyOrNew: string) => {
    if (keyOrNew === NEW_POSITION) {
      onChange({
        ...value,
        positionMode: "new",
        positionKey: "",
        jobTitle: "",
        dateRange: {
          startMonth: "",
          startYear: "",
          endMonth: "",
          endYear: "",
          endPresent: true,
        },
      });
    } else {
      const pos = positions.find((p) => positionToKey(p) === keyOrNew);
      if (pos) {
        onChange({
          ...value,
          positionMode: "select",
          positionKey: keyOrNew,
          jobTitle: pos.jobTitle,
          dateRange: {
            startMonth: pos.startMonth ?? "",
            startYear: pos.startYear ?? "",
            endMonth: pos.endMonth ?? "",
            endYear: pos.endYear ?? "",
            endPresent: pos.endPresent,
          },
        });
      }
    }
  };

  const showCompanyInput = value.companyMode === "new" || companies.length === 0;
  const showPositionFields = value.positionMode === "new" || positions.length === 0;
  const effectiveCompany = value.company;

  return (
    <div className={`space-y-4 ${className}`}>
      {/* Company */}
      <div>
        <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
          Company
        </label>
        {companies.length > 0 ? (
          <>
            <Select
              value={value.companyMode === "new" ? NEW_COMPANY : value.company || ""}
              onChange={handleCompanyChange}
              options={[
                { value: "", label: "Select company…" },
                ...companies.map((c) => ({ value: c, label: c })),
                { value: NEW_COMPANY, label: "+ Add new company" },
              ]}
              className="w-full"
            />
            {showCompanyInput && (
              <input
                type="text"
                value={value.company}
                onChange={(e) => onChange({ ...value, company: e.target.value.trim() })}
                placeholder="Company name"
                className="mt-2 w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40"
              />
            )}
          </>
        ) : (
          <input
            type="text"
            value={value.company}
            onChange={(e) => onChange({ ...value, company: e.target.value.trim() })}
            placeholder="Company name"
            className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40"
            required
          />
        )}
      </div>

      {/* Position (role + dates) - only when company is set */}
      {(effectiveCompany || value.companyMode === "new") && (
        <div>
          <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
            Position (role & dates)
          </label>
          {positions.length > 0 ? (
            <>
              <Select
                value={value.positionMode === "new" ? NEW_POSITION : value.positionKey || ""}
                onChange={handlePositionChange}
                options={[
                  { value: "", label: "Select position…" },
                  ...positions.map((p) => ({
                    value: positionToKey(p),
                    label: `${p.jobTitle} (${p.dateLabel})`,
                  })),
                  { value: NEW_POSITION, label: "+ Add new position" },
                ]}
                className="w-full"
              />
              {showPositionFields && (
                <div className="mt-4 space-y-4">
                  <div>
                    <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
                      Job Title
                    </label>
                    <input
                      type="text"
                      value={value.jobTitle}
                      onChange={(e) => onChange({ ...value, jobTitle: e.target.value })}
                      placeholder="e.g. Senior Product Manager"
                      className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm"
                    />
                  </div>
                  <DateRangeFields
                    value={value.dateRange}
                    onChange={(dr) => onChange({ ...value, dateRange: dr })}
                    startMonthOptional={startMonthOptional}
                  />
                </div>
              )}
            </>
          ) : (
            <div className="space-y-4">
              <div>
                <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
                  Job Title
                </label>
                <input
                  type="text"
                  value={value.jobTitle}
                  onChange={(e) => onChange({ ...value, jobTitle: e.target.value })}
                  placeholder="e.g. Senior Product Manager"
                  className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm"
                  required
                />
              </div>
              <DateRangeFields
                value={value.dateRange}
                onChange={(dr) => onChange({ ...value, dateRange: dr })}
                startMonthOptional={startMonthOptional}
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
