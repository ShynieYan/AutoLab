export function previewPageSize(rowCount: number) {
  if (rowCount <= 0) return 1;
  return rowCount <= 500 ? rowCount : 100;
}
