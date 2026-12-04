import { useTranslation } from 'react-i18next';
import type { GenerationResult } from '../../api/types';
import { ApertusBadge } from '../../components/ApertusBadge';

/**
 * Summary of a generation run: accepted, repaired and rejected templates with
 * the verifier's reasons, the cited excerpts and the sanitized payload (PRIV-03).
 *
 * @param props.result - Result returned by the generator.
 */
export function GenerationReport({ result }: { result: GenerationResult }) {
  const { t } = useTranslation();
  return (
    <div role="status" className="flex flex-col gap-2 rounded-lg bg-slate-50 p-3 text-sm">
      <p className="font-medium">
        {t('generator.created', { count: result.exercises.length })}{' '}
        {result.repaired > 0 && t('generator.repaired', { count: result.repaired })}
      </p>
      {result.exercises.length > 0 && <p>{t('generator.reviewHint')}</p>}
      {result.rejected.length > 0 && (
        <div>
          <p className="text-amber-800">
            {t('generator.rejected', { count: result.rejected.length })}
          </p>
          <ul className="list-disc pl-5 text-slate-600">
            {result.rejected.map((item) => (
              <li key={item.index}>
                {item.prompt ?? t('generator.untitled')}
                <ul className="list-[circle] pl-5 text-xs">
                  {item.issues.map((issue, position) => (
                    <li key={position}>
                      <span className="font-mono">{issue.loc.join('.')}</span>: {issue.message}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        </div>
      )}
      {result.sources.length > 0 && (
        <p className="text-slate-600">
          {t('generator.sources')}{' '}
          {result.sources.map((s) => `${s.document_title} [${s.citation}]`).join(', ')}
        </p>
      )}
      <ApertusBadge model={result.model} />
      <details className="text-xs text-slate-600">
        <summary className="cursor-pointer">🔒 {t('tutor.sentToModel')}</summary>
        <pre className="mt-1 max-h-64 overflow-auto rounded bg-white p-2 whitespace-pre-wrap">
          {result.sent_to_model.map((m) => `[${m.role}]\n${m.content}`).join('\n\n')}
        </pre>
      </details>
    </div>
  );
}
