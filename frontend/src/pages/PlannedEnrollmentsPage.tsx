import { useCallback, useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'
import ErrorMessage from '../components/ErrorMessage'
import EmptyState from '../components/EmptyState'
import LoadingState from '../components/LoadingState'
import { isAuthError } from '../services/api'
import {
  createOwnPlannedEnrollment,
  deleteOwnPlannedEnrollment,
  getAvailableCourses,
  getOwnPlannedEnrollments,
} from '../services/studentApi'
import type { AvailableCourse, PlannedEnrollment } from '../types/student'

type PageData = {
  availableCourses: AvailableCourse[]
  enrollments: PlannedEnrollment[]
}

export default function PlannedEnrollmentsPage() {
  const { user, token, logout } = useAuth()
  const navigate = useNavigate()
  const studentId = user?.student_id ?? null
  const [data, setData] = useState<PageData | null>(null)
  const [loadError, setLoadError] = useState('')
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [courseId, setCourseId] = useState('')
  const [semester, setSemester] = useState('')
  const [busy, setBusy] = useState(false)
  const [isLoading, setIsLoading] = useState(true)

  const load = useCallback(async () => {
    if (!token || studentId === null) return
    setIsLoading(true)
    setLoadError('')
    try {
      const [availableCourses, planned] = await Promise.all([
        getAvailableCourses(studentId, token),
        getOwnPlannedEnrollments(token),
      ])
      setData({ availableCourses, enrollments: planned.enrollments })
    } catch (loadFailure) {
      if (isAuthError(loadFailure)) {
        logout()
        navigate('/login', { replace: true })
        return
      }
      setLoadError(
        loadFailure instanceof Error
          ? loadFailure.message
          : 'Unable to load your plan.',
      )
    } finally {
      setIsLoading(false)
    }
  }, [logout, navigate, studentId, token])

  useEffect(() => {
    void load()
  }, [load])

  useEffect(() => {
    if (
      courseId &&
      data &&
      !data.availableCourses.some((course) => String(course.id) === courseId)
    ) {
      setCourseId('')
    }
  }, [courseId, data])

  const semesterTotals = useMemo(() => {
    const totals = new Map<string, number>()
    for (const enrollment of data?.enrollments ?? []) {
      totals.set(
        enrollment.semester,
        (totals.get(enrollment.semester) ?? 0) + enrollment.credits,
      )
    }
    return [...totals.entries()]
  }, [data])

  async function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!token) return
    const parsedCourseId = Number(courseId)
    if (!Number.isInteger(parsedCourseId) || parsedCourseId <= 0 || !semester.trim()) {
      setActionError('Choose a course and enter a semester.')
      return
    }

    setBusy(true)
    setActionError('')
    setNotice('')
    try {
      await createOwnPlannedEnrollment(token, parsedCourseId, semester.trim())
      setCourseId('')
      setSemester('')
      setNotice('Course added to your semester plan.')
      await load()
    } catch (addError) {
      if (isAuthError(addError)) {
        logout()
        navigate('/login', { replace: true })
        return
      }
      setActionError(
        addError instanceof Error ? addError.message : 'Unable to add the course.',
      )
    } finally {
      setBusy(false)
    }
  }

  async function handleRemove(enrollmentId: number) {
    if (!token) return
    setBusy(true)
    setActionError('')
    setNotice('')
    try {
      await deleteOwnPlannedEnrollment(token, enrollmentId)
      setNotice('Planned course removed.')
      await load()
    } catch (removeError) {
      if (isAuthError(removeError)) {
        logout()
        navigate('/login', { replace: true })
        return
      }
      setActionError(
        removeError instanceof Error
          ? removeError.message
          : 'Unable to remove the course.',
      )
    } finally {
      setBusy(false)
    }
  }

  if (studentId === null) {
    return <EmptyState message="Your account is not linked to a student profile." />
  }

  return (
    <div className="page">
      <header className="page-header">
        <h1>My semester plan</h1>
        <p>Add eligible courses and manage enrollments that are still planned.</p>
      </header>

      {loadError && (
        <ErrorMessage message={loadError} onRetry={() => void load()} />
      )}
      {actionError && (
        <p className="form-error" role="alert">
          {actionError}
        </p>
      )}
      {notice && <p className="success-message">{notice}</p>}

      <section className="panel">
        <h2>Add an eligible course</h2>
        {!data && isLoading ? (
          <LoadingState label="Loading eligible courses..." />
        ) : !data ? null : data.availableCourses.length === 0 ? (
          <EmptyState message="No eligible courses are currently available to add." />
        ) : (
          <form className="profile-form" onSubmit={handleAdd}>
            <label>
              Course
              <select
                value={courseId}
                disabled={busy}
                onChange={(event) => {
                  setCourseId(event.target.value)
                  setActionError('')
                  setNotice('')
                }}
              >
                <option value="">Choose a course</option>
                {data.availableCourses.map((course) => (
                  <option key={course.id} value={course.id}>
                    {course.code} — {course.name} ({course.credits} credits)
                  </option>
                ))}
              </select>
            </label>
            <label>
              Semester
              <input
                value={semester}
                maxLength={30}
                placeholder="e.g. 2027A"
                disabled={busy}
                onChange={(event) => {
                  setSemester(event.target.value)
                  setActionError('')
                  setNotice('')
                }}
              />
            </label>
            <div className="actions">
              <button type="submit" disabled={busy}>
                {busy ? 'Saving...' : 'Add to plan'}
              </button>
            </div>
          </form>
        )}
      </section>

      <section className="panel">
        <h2>Planned courses</h2>
        {!data && isLoading && <LoadingState label="Loading planned courses..." />}
        {data && data.enrollments.length === 0 && (
          <EmptyState message="You do not have any planned courses yet." />
        )}
        {data && data.enrollments.length > 0 && (
          <>
            <div className="semester-totals" aria-label="Semester credit totals">
              {semesterTotals.map(([semesterName, credits]) => (
                <p key={semesterName}>
                  <strong>{semesterName}</strong>
                  <span>{credits} credits planned</span>
                </p>
              ))}
            </div>
            <ul className="planned-list">
              {data.enrollments.map((enrollment) => (
                <li key={enrollment.id} className="planned-item">
                  <div>
                    <strong>
                      {enrollment.code} · {enrollment.name}
                    </strong>
                    <p>
                      {enrollment.semester} · {enrollment.credits} credits ·{' '}
                      {enrollment.difficulty_level} ·{' '}
                      {enrollment.estimated_weekly_hours} hrs/week
                    </p>
                  </div>
                  <button
                    type="button"
                    className="secondary-button"
                    disabled={busy}
                    onClick={() => void handleRemove(enrollment.id)}
                  >
                    Remove
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
    </div>
  )
}
