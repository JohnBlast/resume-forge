import * as SelectPrimitive from "@radix-ui/react-select";
import { ChevronDown } from "lucide-react";
import { cn } from "@/utils/cn";

const EMPTY_SENTINEL = "__rf_empty__";

export interface SelectOption {
  value: string;
  label: string;
}

interface SelectProps {
  value: string;
  onChange: (value: string) => void;
  options: SelectOption[];
  placeholder?: string;
  disabled?: boolean;
  required?: boolean;
  size?: "sm" | "md";
  className?: string;
}

export function Select({
  value,
  onChange,
  options,
  placeholder = "Select…",
  disabled = false,
  required = false,
  size = "md",
  className,
}: SelectProps) {
  const sizeClasses =
    size === "sm" ? "px-3 py-2 text-xs" : "px-4 py-2.5 text-sm";

  // Radix Select does not allow SelectItem with value="". Map empty to sentinel.
  const normalizedOptions = options.map((o) =>
    o.value === "" ? { ...o, value: EMPTY_SENTINEL } : o
  );
  const radixValue = value === "" ? EMPTY_SENTINEL : value;
  const handleChange = (v: string) => onChange(v === EMPTY_SENTINEL ? "" : v);

  return (
    <SelectPrimitive.Root
      value={radixValue}
      onValueChange={handleChange}
      disabled={disabled}
      required={required}
    >
      <SelectPrimitive.Trigger
        className={cn(
          "flex items-center justify-between gap-2 w-full bg-surface-container-low rounded-xl border-none",
          "text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/40",
          "disabled:opacity-50 disabled:cursor-not-allowed",
          sizeClasses,
          className
        )}
      >
        <SelectPrimitive.Value placeholder={placeholder} />
        <SelectPrimitive.Icon asChild>
          <ChevronDown className="w-4 h-4 shrink-0 text-outline" />
        </SelectPrimitive.Icon>
      </SelectPrimitive.Trigger>
      <SelectPrimitive.Portal>
        <SelectPrimitive.Content
          position="popper"
          sideOffset={4}
          className={cn(
            "overflow-hidden bg-surface-container-lowest rounded-xl shadow-lg border border-outline-variant/20",
            "z-50 min-w-[var(--radix-select-trigger-width)]"
          )}
        >
          <SelectPrimitive.Viewport className="p-1">
            {normalizedOptions.map((opt) => (
              <SelectPrimitive.Item
                key={opt.value}
                value={opt.value}
                className={cn(
                  "relative flex items-center px-3 py-2 text-sm rounded-lg cursor-pointer outline-none",
                  "text-on-surface data-[highlighted]:bg-surface-container-low data-[state=checked]:bg-primary/10 data-[state=checked]:text-primary"
                )}
              >
                <SelectPrimitive.ItemText>{opt.label}</SelectPrimitive.ItemText>
              </SelectPrimitive.Item>
            ))}
          </SelectPrimitive.Viewport>
        </SelectPrimitive.Content>
      </SelectPrimitive.Portal>
    </SelectPrimitive.Root>
  );
}
