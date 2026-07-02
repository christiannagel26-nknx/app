/**
 * Format helpers
 */
export function euro(n) {
  const v = Math.round(Number(n) || 0);
  return v.toLocaleString("de-DE") + " €";
}
export function num(n) {
  return (Math.round(Number(n) || 0)).toLocaleString("de-DE");
}
export function fmtDuration(sec) {
  const s = Math.max(0, Math.floor(sec));
  const m = Math.floor(s / 60);
  const r = s - m * 60;
  return `${m}m ${r.toString().padStart(2, "0")}s`;
}
