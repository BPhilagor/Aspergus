import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Button } from '../../components/Button';

interface RestartControlProps {
  busy: boolean;
  onRestart: () => void;
}

/**
 * Starts a new round of the session, whatever the answers already given, with a
 * confirmation step so a click is never enough to lose the current round (SOLVE-07).
 *
 * @param props.busy - Whether an action is in flight.
 * @param props.onRestart - Called once the student confirms.
 */
export function RestartControl({ busy, onRestart }: RestartControlProps) {
  const { t } = useTranslation();
  const [confirming, setConfirming] = useState(false);

  if (!confirming) {
    return (
      <button
        type="button"
        disabled={busy}
        onClick={() => setConfirming(true)}
        className="text-sm text-accent underline"
      >
        {t('player.restart')}
      </button>
    );
  }
  return (
    <div className="flex flex-wrap items-center gap-3">
      <p className="text-sm text-slate-600">{t('player.restartQuestion')}</p>
      <Button
        type="button"
        disabled={busy}
        onClick={() => {
          setConfirming(false);
          onRestart();
        }}
      >
        {t('player.restartConfirm')}
      </Button>
      <button
        type="button"
        onClick={() => setConfirming(false)}
        className="text-sm text-accent underline"
      >
        {t('player.restartCancel')}
      </button>
    </div>
  );
}
