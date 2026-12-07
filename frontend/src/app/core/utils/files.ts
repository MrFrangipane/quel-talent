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

/** Open a file returned by the API client in a new tab (PDF preview). */
export function openFile(file: FileResponse): void {
  const url = URL.createObjectURL(file.data);
  window.open(url, '_blank');
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
