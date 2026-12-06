import React from "react";
import { AlertTriangle, CheckCircle2, HelpCircle, XCircle } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import type { ConfidenceStatusCode } from "../lib/types";

const CONFIG: Record<
  ConfidenceStatusCode,
  {
    bg: string;
    text: string;
    border: string;
    Icon: React.ComponentType<{ className?: string }>;
  }
> = {
  likely_in_stock: {
    bg: "bg-emerald-50",
    text: "text-emerald-800",
    border: "border-emerald-200",
    Icon: CheckCircle2,
  },
  unconfirmed: {
    bg: "bg-amber-50",
    text: "text-amber-800",
    border: "border-amber-200",
    Icon: AlertTriangle,
  },
  likely_out: {
    bg: "bg-rose-50",
    text: "text-rose-800",
    border: "border-rose-200",
    Icon: XCircle,
  },
  no_data: {
    bg: "bg-slate-100",
    text: "text-slate-700",
    border: "border-slate-200",
    Icon: HelpCircle,
  },
};

export function StatusBadge({ statusCode }: { statusCode: ConfidenceStatusCode }) {
  const { t } = useI18n();
  const cfg = CONFIG[statusCode] ?? CONFIG.no_data;
  const Icon = cfg.Icon;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${cfg.bg} ${cfg.text} ${cfg.border}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{t(`status.${statusCode}`)}</span>
    </span>
  );
}
