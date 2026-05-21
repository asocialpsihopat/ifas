export const PROCESSING_STAGE_COLORS: Record<string, { bg: string; text: string }> = {
  completed: { bg: "bg-green-100", text: "text-green-800" },
  stage1: { bg: "bg-yellow-100", text: "text-yellow-800" },
  stage2: { bg: "bg-blue-100", text: "text-blue-800" },
};

export const BATCH_STATUS_COLORS: Record<string, { bg: string; text: string }> = {
  COMPLETED: { bg: "bg-green-100", text: "text-green-800" },
  PROCESSING: { bg: "bg-yellow-100", text: "text-yellow-800" },
  FAILED: { bg: "bg-red-100", text: "text-red-800" },
};

export const STAGE_EMOJIS: Record<string, string> = {
  completed: "✨",
  stage1: "⏳",
  stage2: "🔄",
};
