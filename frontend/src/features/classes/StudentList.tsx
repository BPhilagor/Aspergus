import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { fetchStudents } from '../../api/classes';
import type { Student } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';

/**
 * Lists the students of a class, for its teacher (CLS-03).
 *
 * @param props.classId - Class identifier.
 */
export function StudentList({ classId }: { classId: number }) {
  const { t } = useTranslation();
  const [students, setStudents] = useState<Student[] | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    fetchStudents(classId).then(setStudents).catch(setError);
  }, [classId]);

  if (error) return <ErrorMessage error={error} />;
  if (students === null) return <p className="text-sm text-slate-500">{t('common.loading')}</p>;
  if (students.length === 0)
    return <p className="text-sm text-slate-500">{t('classes.noStudents')}</p>;
  return (
    <ul className="flex flex-wrap gap-2">
      {students.map((student) => (
        <li key={student.id} className="rounded-full bg-slate-100 px-3 py-1 text-sm">
          {student.display_name}
        </li>
      ))}
    </ul>
  );
}
