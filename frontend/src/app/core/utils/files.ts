import { FileResponse } from '../api/api-client';

/** Trigger a browser download for a file returned by the API client. */
export function downloadFile(file: FileResponse, fallbackName: string): void {
  const url = URL.createObjectURL(file.data);
  const link = document.createElement('a');
  link.href = url;
  link.download = file.fileName || fallbackName;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Download a table as an Excel-friendly CSV (UTF-8 BOM, `;` delimiter), like the backend exports. */
export function downloadCsv(
  columns: string[],
  rows: Record<string, unknown>[],
  fileName: string,
): void {
  const escape = (value: unknown): string => {
    const text = String(value ?? '').replace(/"/g, '""');
    return /[;"\r\n]/.test(text) ? `"${text}"` : text;
  };
  const lines = [columns, ...rows.map((row) => columns.map((column) => row[column]))];
  const content = '﻿' + lines.map((line) => line.map(escape).join(';')).join('\r\n');
  const url = URL.createObjectURL(new Blob([content], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Open a file returned by the API client in a new tab (PDF preview). */
export function openFile(file: FileResponse): void {
  const url = URL.createObjectURL(file.data);
  window.open(url, '_blank');
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
