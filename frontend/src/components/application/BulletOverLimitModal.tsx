import ConfirmationModal from "@/components/common/ConfirmationModal";

interface Props {
  open: boolean;
  company: string;
  title: string;
  currentCount: number;
  maxPerRole: number;
  isLoading?: boolean;
  onConfirm: () => void | Promise<void>;
  onCancel: () => void;
}

export default function BulletOverLimitModal({
  open,
  company,
  title,
  currentCount,
  maxPerRole,
  isLoading = false,
  onConfirm,
  onCancel,
}: Props) {
  if (!open) return null;
  return (
    <ConfirmationModal
      title="Above profile bullet ceiling"
      message={`You already have ${currentCount} bullet${currentCount === 1 ? "" : "s"} for ${company} · ${title}.\n\nYour profile sets a maximum of ${maxPerRole} per role to guide generation and length. You can still add another if you want.`}
      confirmLabel="Add anyway"
      cancelLabel="Cancel"
      onConfirm={onConfirm}
      onCancel={onCancel}
      isLoading={isLoading}
    />
  );
}
