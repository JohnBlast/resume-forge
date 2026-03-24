import * as RadixTooltip from "@radix-ui/react-tooltip";

interface TooltipProps {
  content: string;
  children: React.ReactNode;
  /** Optional side for positioning */
  side?: "top" | "right" | "bottom" | "left";
}

/**
 * Accessible tooltip using Radix UI. Uses design tokens for consistent
 * dark tooltip styling (inverse-surface). Shows quickly on hover (150ms).
 * Requires TooltipProvider in app root.
 */
export default function Tooltip({ content, children, side = "top" }: TooltipProps) {
  return (
    <RadixTooltip.Root delayDuration={150}>
      <RadixTooltip.Trigger asChild>{children}</RadixTooltip.Trigger>
      <RadixTooltip.Portal>
        <RadixTooltip.Content
          side={side}
          sideOffset={6}
          className="z-50 max-w-xs rounded-lg bg-inverse-surface px-3 py-2 text-sm text-inverse-on-surface shadow-lg outline-none"
        >
          {content}
        </RadixTooltip.Content>
      </RadixTooltip.Portal>
    </RadixTooltip.Root>
  );
}
