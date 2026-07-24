import { useCallback, useEffect, useState } from 'react'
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
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [courseId, setCourseId] = useState('')
  const [semester, setSemester] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    if (!token || studentId === null) return
    setError('')
    try {
      const [availableCourses, planned] = await Promise.all([
        getAvailableCourses(studentId, token),
        getOwnPlannedEnrollments(token),
      ])
      setData({ availableCourses, enrollments: planned.enrollments })
    } catch (loadError) {
      if (isAuthError(loadError)) {
        logout()
        navigate('/login', { replace: true })
        return
      }
      setError(loadError instanceof Error ? loadError.message : 'Unable to load your plan.')
    }
  }, [logout, navigate, studentId, token])

  useEffect(() => {
    void load()
  }, [load])

  async function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!token) return
    const parsedCourseId = Number(courseId)
    if (!Number.isInteger(parsedCourseId) || parsedCourseId <= 0 || !semester.trim()) {
      setError('Choose a course and enter a semester.')
      return
    }

    setBusy(true)
    setError('')
    setNotice('')
    try {
      await createOwnPlannedEnrollment(token, parsedCourseId, semester.trim())
      setCourseId('')
      setSemester('')
      setNotice('Course added to your semester plan.')
      await load()
    } catch (addError) {
      setError(addError instanceof Error ? addError.message : 'Unable to add the course.')
    } finally {
      setBusy(false)
    }
  }

  async function handleRemove(enrollmentId: number) {
    if (!token) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await deleteOwnPlannedEnrollment(token, enrollmentId)
      setNotice('Planned course removed.')
      await load()
    } catch (removeError) {
      setError(
        removeError instanceof Error ? removeError.message : 'Unable to remove the course.',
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

      {error && <ErrorMessage message={error} onRetry={() => void load()} />}
      {notice && <p className="success-message">{notice}</p>}

      <section className="panel">
        <h2>Add an eligible course</h2>
        {!data && !error ? (
          <LoadingState label="Loading eligible courses..." />
        ) : (
          <form className="profile-form" onSubmit={handleAdd}>
            <label>
              Course
              <select value={courseId} onChange={(event) => setCourseId(event.target.value)}>
                <option value="">Choose a course</option>
                {data?.availableCourses.map((course) => (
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
                onChange={(event) => setSemester(event.target.value)}
              />
            </label>
            <div className="actions">
              <button type="submit" disabled={busy || !data?.availableCourses.length}>
                {busy ? 'Saving...' : 'Add to plan'}
              </button>
            </div>
          </form>
        )}
      </section>

      <section className="panel">
        <h2>Planned courses</h2>
        {data && data.enrollments.length === 0 && (
          <EmptyState message="You do not have any planned courses yet." />
        )}
        {data && data.enrollments.length > 0 && (
          <ul className="planned-list">
            {data.enrollments.map((enrollment) => (
              <li key={enrollment.id} className="planned-item">
                <div>
                  <strong>
                    {enrollment.code} · {enrollment.name}
                  </strong>
                  <p>
                    {enrollment.semester} · {enrollment.credits} credits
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
        )}
      </section>
    </div>
  )
}
