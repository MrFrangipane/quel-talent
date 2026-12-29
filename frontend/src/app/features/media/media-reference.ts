import { MediaFileResponse } from '../../core/api/api-client';

/** What a template writes for a file of the media library: its address, once rendered. */
export function mediaReference(file: Pick<MediaFileResponse, 'key'>): string {
  return `{{ media.${file.key} }}`;
}
