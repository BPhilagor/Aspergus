import { useTranslation } from 'react-i18next';
import { documentFileUrl } from '../../api/documents';
import type { Citation } from '../../api/types';
import { parseCitation } from './citations';

/**
 * A cited course excerpt, expandable, with a link to its document (TUT-03, DOC-05).
 *
 * @param props.label - Citation label such as `doc:3#2`.
 * @param props.source - Resolved excerpt, if known.
 */
export function SourceDetails({ label, source }: { label: string; source?: Citation }) {
  const { t } = useTranslation();
  const ref = parseCitation(label);
  if (!ref) return null;
  return (
    <details className="max-w-[90%] text-xs text-slate-600">
      <summary className="cursor-pointer">
        📖 {t('tutor.source', { title: source?.document_title ?? label, index: ref.index + 1 })}
      </summary>
      {source && <blockquote className="mt-1 border-l-2 pl-2">{source.text}</blockquote>}
      <a
        href={documentFileUrl(ref.documentId)}
        target="_blank"
        rel="noopener noreferrer"
        className="text-accent underline"
      >
        {t('tutor.openDocument')}
      </a>
    </details>
  );
}
