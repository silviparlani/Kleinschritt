import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BookOpen, Headphones, Mic, PenLine, Sprout, Layers3, Check, BookMarked, Lightbulb, ListChecks, ChevronDown, LogOut, Square, Rabbit, Turtle } from 'lucide-react'
import { api, ApiError } from './api'
import type { Block, Concepts, Home, Unit, Topic, Introduction, TutorMessage } from './types'
import { AuthGate } from './auth'
import './styles.css'

type Pending = { path: string; body: object; destination: 'lesson' | 'home' }
const practiceSections = [
  { name: 'Reading', icon: BookOpen },
  { name: 'Listening', icon: Headphones },
  { name: 'Writing', icon: PenLine },
  { name: 'Speaking', icon: Mic },
]

function routePath(path: string) {
  if (path === '/settings') return '/'
  if (path === '/course' || path === '/progress') return '/lessons'
  return path
}

function topicProgress(topic: Topic) {
  if (topic.checked) return { state: 'mastered', label: 'Mastered' }
  if (topic.state === 'introduced' || topic.state === 'practising') return { state: 'practising', label: 'In progress' }
  return { state: 'not-started', label: 'Not started' }
}

function App({ signOut }: { signOut?: () => Promise<void> }) {
  const [path, setPath] = useState(routePath(window.location.pathname))
  const [home, setHome] = useState<Home | null>(null)
  const [block, setBlock] = useState<Block | null>(null)
  const [course, setCourse] = useState<Unit[]>([])
  const [concepts, setConcepts] = useState<Concepts | null>(null)
  const [introduction, setIntroduction] = useState<Introduction | null>(null)
  const [tutorOpen, setTutorOpen] = useState(false)
  const [tutorQuestion, setTutorQuestion] = useState('')
  const [tutorError, setTutorError] = useState('')
  const tutorPending = useRef<{ requestId: string; lessonId: string; question: string } | null>(null)
  const tutorInput = useRef<HTMLTextAreaElement>(null)
  const [answer, setAnswer] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [refresh, setRefresh] = useState(0)
  const [level, setLevel] = useState('A1')
  const [topicPicker, setTopicPicker] = useState<string | null>(null)
  const [topicLevel, setTopicLevel] = useState('A1')
  const [practiceMode, setPracticeMode] = useState<'general' | 'topic'>('general')
  const [topicSkill, setTopicSkill] = useState('reading')
  const [recording, setRecording] = useState(false)
  const [speechError, setSpeechError] = useState('')
  const pending = useRef<Pending | null>(null)
  const busyRef = useRef(false)
  const heading = useRef<HTMLHeadingElement>(null)
  const answerInput = useRef<HTMLInputElement | HTMLTextAreaElement | null>(null)
  const mediaRecorder = useRef<MediaRecorder | null>(null)
  const mediaStream = useRef<MediaStream | null>(null)
  const audioChunks = useRef<Blob[]>([])
  const recordingTimer = useRef<number | null>(null)
  const audioUrlRef = useRef('')
  const discardRecording = useRef(false)
  const [recordedAudio, setRecordedAudio] = useState<Blob | null>(null)
  const [recordedAudioUrl, setRecordedAudioUrl] = useState('')
  const isLesson = path.startsWith('/lesson/')
  const isIntroduction = path.startsWith('/topics/')

  function go(next: string) {
    if (next !== path) window.history.pushState({}, '', next)
    setPath(next)
    setError('')
    window.scrollTo({ top: 0, behavior: 'instant' })
  }
  useEffect(() => {
    const back = () => {
      const next = routePath(window.location.pathname)
      if (next !== window.location.pathname) window.history.replaceState({}, '', next)
      setPath(next); setError('')
    }
    const initial = routePath(window.location.pathname)
    if (initial !== window.location.pathname) window.history.replaceState({}, '', initial)
    window.addEventListener('popstate', back)
    return () => window.removeEventListener('popstate', back)
  }, [])
  useEffect(() => {
    let active = true
    setLoading(true); setError('')
    async function load() {
      try {
        const h = await api<Home>('/home')
        if (!active) return
        setHome(h)
        if (path.startsWith('/lesson/')) {
          const b = await api<Block>(`/blocks/${path.split('/')[2]}`)
          if (active) { setBlock(b); setAnswer(b.draft) }
        } else if (path.startsWith('/topics/')) {
          const topicId = path.split('/')[2]
          let data = await api<Introduction>(`/topics/${topicId}/introduction`)
          if (!active) return
          if (!data.lesson) data = await api<Introduction>(`/topics/${topicId}/introduction/prepare`, { requestId: crypto.randomUUID() })
          if (active) { setIntroduction(data); setLevel(data.level) }
        } else if (path === '/lessons') {
          const data = await api<{ units: Unit[] }>('/course')
          if (active) setCourse(data.units)
        } else if (['/grammar', '/vocabulary'].includes(path)) {
          const data = await api<Concepts>('/concepts')
          if (active) setConcepts(data)
        }
      } catch (e) { if (active) setError((e as Error).message) }
      finally { if (active) setLoading(false) }
    }
    void load()
    return () => { active = false }
  }, [path, refresh])
  useEffect(() => {
    if (!loading) heading.current?.focus({ preventScroll: true })
  }, [path, loading, block?.phase, block?.cursor])
  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => {
      if (isLesson && block?.phase === 'answering' && answer !== block.draft) { e.preventDefault() }
    }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [isLesson, block, answer])
  useEffect(() => {
    setIntroduction(null); setTutorOpen(false); setTutorQuestion(''); setTutorError(''); tutorPending.current = null
  }, [path])
  useEffect(() => {
    const lessonSkills = introduction?.practiceSkills.filter(skill => skill !== 'vocabulary') ?? []
    if (lessonSkills.length && !lessonSkills.includes(topicSkill)) {
      setTopicSkill(lessonSkills[0])
    }
  }, [introduction?.topicId, introduction?.practiceSkills, topicSkill])
  useEffect(() => {
    setSpeechError(''); setRecording(false)
    if (recordingTimer.current !== null) window.clearTimeout(recordingTimer.current)
    discardRecording.current = true
    if (mediaRecorder.current?.state === 'recording') mediaRecorder.current.stop()
    mediaRecorder.current = null
    mediaStream.current?.getTracks().forEach(track => track.stop()); mediaStream.current = null
    if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current)
    audioUrlRef.current = ''; setRecordedAudio(null); setRecordedAudioUrl('')
  }, [path, block?.id, block?.cursor])
  useEffect(() => { if (tutorOpen) tutorInput.current?.focus() }, [tutorOpen])

  async function completeIntroduction() {
    if (!introduction?.lesson || busyRef.current) return
    busyRef.current = true; setBusy(true); setError('')
    try {
      const data = await api<Introduction>(`/topics/${introduction.topicId}/introduction/complete`, {
        requestId: crypto.randomUUID(), lessonId: introduction.lesson.id,
      })
      setIntroduction(data)
    } catch (e) { setError((e as Error).message) }
    finally { busyRef.current = false; setBusy(false) }
  }

  function startTopicPractice() {
    if (!introduction?.completed) return
    void perform({ path: `/topics/${introduction.topicId}/practice/plan`,
      body: { requestId: crypto.randomUUID() }, destination: 'lesson' })
  }
  function startTopicSkill(skill: string) {
    if (!introduction?.completed) return
    void perform({ path: `/practice/${skill}/plan`,
      body: { requestId: crypto.randomUUID(), topicId: introduction.topicId }, destination: 'lesson' })
  }
  function startMasteryTest() {
    if (!introduction?.completed) return
    void perform({ path: `/topics/${introduction.topicId}/mastery-test/plan`, body: { requestId: crypto.randomUUID() }, destination: 'lesson' })
  }

  async function askTutor() {
    if (!introduction?.lesson || busyRef.current || (!tutorQuestion.trim() && !tutorPending.current)) return
    busyRef.current = true; setBusy(true); setTutorError('')
    const body = tutorPending.current || { requestId: crypto.randomUUID(), lessonId: introduction.lesson.id, question: tutorQuestion.trim() }
    tutorPending.current = body
    try {
      const data = await api<{ answer: string; messages: TutorMessage[] }>(`/topics/${introduction.topicId}/introduction/ask`, body)
      setIntroduction(current => current ? { ...current, messages: data.messages } : current)
      setTutorQuestion(''); tutorPending.current = null
    } catch (e) {
      setTutorError((e as Error).message)
      if (!(e instanceof ApiError) || !['CONNECTION', 'STORE_CONFLICT'].includes(e.code)) tutorPending.current = null
    } finally { busyRef.current = false; setBusy(false) }
  }

  async function perform(request: Pending) {
    if (busyRef.current) return
    busyRef.current = true; setBusy(true); setError(''); pending.current = request
    try {
      const b = await api<Block>(request.path, request.body)
      pending.current = null; setBlock(b); setAnswer(b.draft)
      if (request.path.endsWith('/submit') && b.phase === 'feedback' && b.feedback?.tone === 'success') {
        const next = await api<Block>(`/blocks/${b.id}/advance`, { requestId: crypto.randomUUID(), expectedVersion: b.version })
        setBlock(next); setAnswer(next.draft)
      }
      if (request.destination === 'home') { go('/'); setRefresh(n => n + 1) }
      else go(`/lesson/${b.id}`)
    } catch (e) {
      setError((e as Error).message)
      if (!(e instanceof ApiError) || !['CONNECTION', 'STORE_CONFLICT', 'READING_UNAVAILABLE'].includes(e.code)) pending.current = null
    } finally { setBusy(false); busyRef.current = false }
  }
  function start(regenerate = false) { void perform({ path: '/reading/plan', body: { requestId: crypto.randomUUID(), regenerate, level: block?.reading?.level || topicLevel, ...(block?.topicId ? { topicId: block.topicId } : {}) }, destination: 'lesson' }) }
  function startSkill(skill: string, regenerate = false) {
    void perform({ path: `/practice/${skill}/plan`, body: { requestId: crypto.randomUUID(), regenerate, level: block?.practiceLevel || topicLevel, ...(block?.topicId ? { topicId: block.topicId } : {}) }, destination: 'lesson' })
  }
  function restartCurrent() {
    if (!block || block.skill === 'reading') start()
    else startSkill(block.skill)
  }
  function playGerman(text?: string, rate = 1) {
    if (!text || !('speechSynthesis' in window)) { setSpeechError('Audio playback is not available in this browser.'); return }
    window.speechSynthesis.cancel()
    setSpeechError('')
    // Keep this as one utterance and call it directly from the tap handler.
    // iOS Safari can reject delayed or queued utterances after user activation.
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = 'de-DE'; utterance.rate = rate
    const voice = window.speechSynthesis.getVoices().find(candidate => candidate.lang.toLowerCase().startsWith('de'))
    if (voice) utterance.voice = voice
    utterance.onerror = () => setSpeechError('Audio playback failed. Try again or check your phone’s silent mode and volume.')
    window.speechSynthesis.speak(utterance)
    window.speechSynthesis.resume()
  }
  function stopRecording() {
    if (recordingTimer.current !== null) window.clearTimeout(recordingTimer.current)
    if (mediaRecorder.current?.state === 'recording') mediaRecorder.current.stop()
    setRecording(false)
  }
  async function toggleRecording() {
    if (recording) {
      stopRecording()
      return
    }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setSpeechError('Audio recording is not available in this browser. You can use keyboard dictation or type your answer.')
      return
    }
    try {
      setSpeechError('')
      discardRecording.current = false
      if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current)
      audioUrlRef.current = ''; setRecordedAudio(null); setRecordedAudioUrl('')
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      mediaStream.current = stream; audioChunks.current = []
      const supported = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/webm']
        .find(type => MediaRecorder.isTypeSupported(type))
      const recorder = supported ? new MediaRecorder(stream, { mimeType: supported }) : new MediaRecorder(stream)
      recorder.ondataavailable = event => { if (event.data.size) audioChunks.current.push(event.data) }
      recorder.onerror = () => { setSpeechError('Recording stopped unexpectedly. Try again.'); setRecording(false) }
      recorder.onstop = () => {
        stream.getTracks().forEach(track => track.stop()); mediaStream.current = null
        if (discardRecording.current) return
        const blob = new Blob(audioChunks.current, { type: recorder.mimeType || 'audio/webm' })
        if (blob.size < 200) { setSpeechError('The recording was empty. Try again.'); return }
        const url = URL.createObjectURL(blob); audioUrlRef.current = url
        setRecordedAudio(blob); setRecordedAudioUrl(url); setRecording(false)
      }
      mediaRecorder.current = recorder; recorder.start(250); setRecording(true)
    } catch {
      mediaStream.current?.getTracks().forEach(track => track.stop()); mediaStream.current = null
      setRecording(false)
      setSpeechError('Microphone access was not available. Allow it for this site, or use keyboard dictation.')
    }
  }
  function audioBase64(blob: Blob) {
    return new Promise<string>((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(String(reader.result).split(',')[1] || '')
      reader.onerror = () => reject(new Error('The recording could not be prepared.'))
      reader.readAsDataURL(blob)
    })
  }
  async function submitActivity(event: React.FormEvent) {
    event.preventDefault()
    if (!block?.task) return
    const extra: Record<string, unknown> = { opportunityId: block.opportunityId,
      answers: { [block.task.responseKeys[0]]: answer } }
    if (block.skill === 'speaking' && recordedAudio) {
      try {
        extra.audioBase64 = await audioBase64(recordedAudio)
        extra.audioMimeType = recordedAudio.type.split(';')[0] || 'audio/webm'
      } catch (reason) { setSpeechError((reason as Error).message); return }
    }
    act('submit', extra)
  }
  function insertGermanCharacter(character: string) {
    const input = answerInput.current
    const start = input?.selectionStart ?? answer.length
    const end = input?.selectionEnd ?? start
    setAnswer(answer.slice(0, start) + character + answer.slice(end))
    window.requestAnimationFrame(() => {
      input?.focus(); input?.setSelectionRange(start + character.length, start + character.length)
    })
  }
  function act(operation: string, extra: object = {}, destination: 'lesson' | 'home' = 'lesson') {
    if (!block) return
    void perform({ path: `/blocks/${block.id}/${operation}`, body: { requestId: crypto.randomUUID(), expectedVersion: block.version, ...extra }, destination })
  }
  async function navigate(next: string) {
    if (busyRef.current) return
    go(next)
  }
  async function leaveAccount() {
    if (!signOut || busyRef.current) return
    busyRef.current = true; setBusy(true); setError('')
    try {
      await signOut()
    } catch (e) { setError((e as Error).message) }
    finally { busyRef.current = false; setBusy(false) }
  }
  async function section(name: string) {
    if (name === 'Lessons') { go('/lessons'); return }
    const skill = name.toLowerCase()
    if (course.length === 0) {
      try { const data = await api<{ units: Unit[] }>('/course'); setCourse(data.units) } catch { /* generalized practice remains available */ }
    }
    setTopicPicker(skill); setPracticeMode('general'); setTopicLevel(level)
  }
  // A failed request remains available for the Retry button, but must never
  // lock the learner out of every other section.
  const disabled = busy
  const isChecklist = path === '/lessons'
  const levelTopics = course.filter(unit => unit.level === level).flatMap(unit => unit.topics)
  const masteredTopics = levelTopics.filter(topic => topic.checked).length
  const masteredPercent = levelTopics.length ? Math.round(masteredTopics / levelTopics.length * 100) : 0
  const availableTopics = course.flatMap(unit => unit.level === topicLevel ? unit.topics : [])

  return <>
    <a className="skip-link" href="#content">Skip to content</a>
    <header className="app-header">
      <button className="brand" onClick={() => void navigate('/')} aria-label="Kleinschritt home"><Sprout size={28} /><span>Kleinschritt</span></button>
      {signOut && <button className="icon-button" aria-label="Sign out" title="Sign out" disabled={busy} onClick={() => void leaveAccount()}><LogOut size={21}/></button>}
    </header>
    <main id="content" className={path === '/' ? 'home' : ''}>
      {error && <div className="error" role="alert"><p>{error}</p><button disabled={busy} onClick={() => pending.current ? void perform(pending.current) : setRefresh(n => n + 1)}>{pending.current ? 'Retry' : 'Reload'}</button></div>}
      {loading ? <p className="loading" role="status">{isIntroduction ? 'Preparing introduction…' : 'Loading…'}</p> : <>
        {path === '/' && busy && <p className="generation-status" role="status">Preparing activity…</p>}
        {path === '/' && <div className="home-actions">
          <button className="wide-choice choice-lessons" onClick={() => section('Lessons')} disabled={disabled}><span className="choice-icon"><Layers3 size={27} strokeWidth={1.8} /></span><span className="choice-name">Start a new lesson</span></button>
          <section className="practice-section" aria-labelledby="practice-heading">
            <h2 id="practice-heading">Practice</h2>
            <div className="practice-grid">
              {practiceSections.map(({ name, icon: Icon }) => <button className={`choice choice-${name.toLowerCase()}`} key={name} onClick={() => void section(name)} disabled={disabled} title={name === 'Reading' && home?.resume ? 'Resume reading' : undefined}><span className="choice-icon"><Icon size={29} strokeWidth={1.8} /></span><span className="choice-name">{name}</span></button>)}
            </div>
          </section>
          {topicPicker && <section className="topic-picker" aria-labelledby="topic-picker-heading"><div className="topic-picker-header"><h2 id="topic-picker-heading">{topicPicker[0].toUpperCase() + topicPicker.slice(1)} practice</h2><button className="text-button" onClick={() => setTopicPicker(null)}>Close</button></div><div className="level-tabs practice-level-tabs" role="group" aria-label="CEFR level">{['A1', 'A2', 'B1'].map(value => <button key={value} aria-pressed={topicLevel === value} className={topicLevel === value ? 'selected' : ''} onClick={() => setTopicLevel(value)}>{value}</button>)}</div><div className="practice-mode-tabs" role="group" aria-label="Practice mode"><button className={practiceMode === 'general' ? 'selected' : ''} aria-pressed={practiceMode === 'general'} onClick={() => setPracticeMode('general')}>General practice</button><button className={practiceMode === 'topic' ? 'selected' : ''} aria-pressed={practiceMode === 'topic'} onClick={() => setPracticeMode('topic')}>Topic-specific practice</button></div>{practiceMode === 'general' ? <button className="primary" onClick={() => { setTopicPicker(null); topicPicker === 'reading' ? start() : startSkill(topicPicker) }}>Start general practice</button> : <div className="topic-picker-topic"><label htmlFor="home-topic">Topic</label><select id="home-topic" value="" onChange={event => { const topic = availableTopics.find(item => item.id === event.target.value); if (!topic) return; setTopicPicker(null); void perform({ path: topicPicker === 'reading' ? `/topics/${topic.id}/practice/plan` : `/practice/${topicPicker}/plan`, body: { requestId: crypto.randomUUID(), topicId: topic.id }, destination: 'lesson' }) }}><option value="">Choose a {topicLevel} topic…</option>{availableTopics.map(topic => <option key={topic.id} value={topic.id}>{topic.label}</option>)}</select></div>}</section>}
          <button className="wide-choice choice-vocabulary" onClick={() => void section('Vocabulary')} disabled={disabled}><span className="choice-icon"><BookMarked size={27} strokeWidth={1.8} /></span><span className="choice-name">Vocabulary practice</span></button>
        </div>}

        {isChecklist && <section className="checklist">
          <h1 ref={heading} tabIndex={-1}>Lessons</h1>
          <div className="level-tabs" role="group" aria-label="CEFR level">{['A1', 'A2', 'B1'].map(l => <button key={l} aria-pressed={level === l} className={level === l ? 'selected' : ''} onClick={() => setLevel(l)}>{l}</button>)}</div>
          <div className="level-progress">
            <div className="progress-label"><span>{level} topics mastered</span><strong>{masteredPercent}%</strong></div>
            <div className="progress-track" role="progressbar" aria-label={`${level} topics mastered`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={masteredPercent}><span style={{ width: `${masteredPercent}%` }} /></div>
          </div>
          {course.filter(u => u.level === level).map(unit => <details key={unit.id} open={unit.available || undefined} className="unit">
            <summary><span>{unit.title}</span><ChevronDown size={17} /></summary>
            <ul>{unit.topics.map(topic => {
              const status = topicProgress(topic)
              return <li key={topic.id}><div className="topic-row">
                <span className="topic-status" data-state={status.state} role="checkbox" aria-checked={topic.checked ? true : status.state === 'practising' ? 'mixed' : false} aria-readonly="true" aria-label={`${topic.label}: ${status.label}`} tabIndex={0} title={status.label}></span>
                <button className="topic-name topic-link" disabled={!unit.available} onClick={() => void navigate(`/topics/${topic.id}`)}>{topic.label}</button>
                <span className="topic-status-label">{unit.available ? status.label : 'Not available'}</span>
              </div></li>
            })}</ul>
          </details>)}
        </section>}

        {isIntroduction && introduction?.lesson && <section className="introduction">
          <div className="lesson-toolbar"><button className="text-button" onClick={() => void navigate('/lessons')}>Back to lessons</button><span>{introduction.level} · Introduction</span></div>
          <article className="lesson-panel introduction-panel">
            <h1 ref={heading} tabIndex={-1}>{introduction.title}</h1>
            {introduction.completed && <section className="topic-progress-card" aria-labelledby="mastery-heading"><h2 id="mastery-heading">Mastery progress</h2>{introduction.progress.filter(item => item.skill !== 'vocabulary').map(item => <div className="topic-progress-row" key={item.skill}><div className="progress-label"><span>{item.label}</span><strong>{item.percent}%</strong></div><div className="progress-track" role="progressbar" aria-label={`${item.label} mastery`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={item.percent}><span style={{ width: `${item.percent}%` }} /></div><small>{item.state === 'not-started' ? 'Not started' : item.state === 'in-progress' ? 'In progress' : 'Mastered'}</small></div>)}<button className="secondary mastery-button" disabled={busy} onClick={startMasteryTest}>Mark as mastered</button></section>}
            <details className="intro-content" open={!introduction.completed}><summary>{introduction.completed ? 'Review lesson content' : 'Lesson content'}</summary><p>{introduction.lesson.introduction}</p>
            <h2>How to use</h2><ul>{introduction.lesson.usage.map((text, i) => <li key={i}>{text}</li>)}</ul>
            <h2>Examples</h2><div className="intro-examples">{introduction.lesson.examples.map((example, i) => <div className="intro-example" key={i}>
              <p lang="de">{example.german}</p><p>{example.english}</p><p className="example-note">{example.note}</p>
            </div>)}</div>
            <h2>Key notes</h2><ul>{introduction.lesson.notes.map((text, i) => <li key={i}>{text}</li>)}</ul></details>
            <div className="actions intro-actions">
              {introduction.completed && introduction.practiceSkills.filter(skill => skill !== 'vocabulary').length
                ? <div className="topic-practice-actions"><strong>Practice this topic</strong><label htmlFor="topic-skill">Skill</label><select id="topic-skill" value={topicSkill} onChange={event => setTopicSkill(event.target.value)} disabled={busy}>{introduction.practiceSkills.filter(skill => skill !== 'vocabulary').map(skill => <option key={skill} value={skill}>{skill[0].toUpperCase() + skill.slice(1)}</option>)}</select><button className="primary" disabled={busy} onClick={() => topicSkill === 'reading' ? startTopicPractice() : startTopicSkill(topicSkill)}>Start practice</button></div>
                : introduction.completed
                ? <button className="primary" disabled>Practice not available yet</button>
                : <button className="primary" disabled={busy} onClick={() => void completeIntroduction()}>Complete introduction</button>}
              <button className="secondary" aria-expanded={tutorOpen} aria-controls="intro-tutor" onClick={() => setTutorOpen(open => !open)}>Any questions?</button>
            </div>
            {tutorOpen && <section id="intro-tutor" className="intro-tutor" aria-labelledby="tutor-heading">
              <h2 id="tutor-heading">Ask the tutor</h2>
              <div className="tutor-messages" role="log" aria-label="Tutor conversation" aria-live="polite">{introduction.messages.map((message, i) => <div className={`tutor-message ${message.role}`} key={i}><strong>{message.role === 'user' ? 'You' : 'Tutor'}</strong><p>{message.text}</p></div>)}</div>
              <form onSubmit={event => { event.preventDefault(); void askTutor() }}>
                <label className="answer-label" htmlFor="tutor-question">Your question</label>
                <textarea ref={tutorInput} id="tutor-question" className="answer-input" rows={3} maxLength={1200} value={tutorQuestion} onChange={event => setTutorQuestion(event.target.value)} disabled={busy || Boolean(tutorPending.current)} />
                {tutorError && <p className="tutor-error" role="alert">{tutorError}</p>}
                <button className="primary" type="submit" disabled={busy || (!tutorQuestion.trim() && !tutorPending.current)}>{busy ? 'Thinking…' : tutorPending.current ? 'Retry' : 'Send'}</button>
              </form>
            </section>}
          </article>
        </section>}

        {isLesson && block && <section className="lesson">
          <div className="lesson-toolbar"><span>{block.practiceTopic ? `${block.practiceLevel} · ${block.practiceTopic} · ${block.title.replace(' practice', '')}` : block.title}</span><button className="text-button" disabled={disabled} onClick={() => block.skill === 'reading' ? start(true) : startSkill(block.skill, true)}>Regenerate set</button></div>
          {['expired', 'finished'].includes(block.status) ? <div className="lesson-panel"><h1 ref={heading} tabIndex={-1}>{block.status === 'expired' ? 'Lesson expired' : 'Lesson complete'}</h1><button className="primary" onClick={restartCurrent} disabled={disabled}>Start lesson</button></div>
          : block.phase === 'complete' ? <div className="lesson-panel"><h1 ref={heading} tabIndex={-1}>{block.kind === 'mastery-test' ? 'Mastery check complete' : 'Lesson complete'}</h1><p>You finished all {block.total} questions.</p><div className="actions"><button className="primary" onClick={() => act('finish', {}, 'home')} disabled={disabled}>Finish</button>{block.kind !== 'mastery-test' && <button className="secondary" onClick={() => act('continue')} disabled={disabled}>{busy ? 'Preparing…' : 'Continue lesson'}</button>}</div></div>
          : block.phase === 'reading' && block.reading ? <article className="lesson-panel reading-panel">
            <h1 ref={heading} tabIndex={-1} lang="de">{block.reading.title}</h1>
            <div className="reading-passage" lang="de">{block.reading.passage}</div>
            <button className="primary" disabled={disabled} onClick={() => act('advance')}>Practice</button>
          </article>
          : <div className="lesson-panel">
            <div className="question-number">{block.cursor + 1} / {block.total}</div>
            {block.phase === 'teaching' && block.teaching ? <>
              <h1 ref={heading} tabIndex={-1}>{block.teaching.title}</h1><p>{block.teaching.explanation}</p><div className="passage" lang="de">{block.teaching.example}</div><button className="primary" disabled={disabled} onClick={() => act('advance')}>Practise</button>
            </> : <>
              <h1 ref={heading} tabIndex={-1}>{block.task?.prompt}</h1>
              {block.reading ? <details className="passage-reference"><summary>Passage</summary><div className="reading-passage" lang="de">{block.reading.passage}</div></details>
                : block.skill === 'listening' ? <div className="audio-practice"><div><strong>Play audio</strong><small>Listen as many times as you need.</small></div><div className="audio-speed-buttons"><button className="secondary" type="button" onClick={() => playGerman(block.task?.audioText, 1)}><Rabbit size={19} />Normal 1×</button><button className="secondary" type="button" onClick={() => playGerman(block.task?.audioText, .65)}><Turtle size={19} />Slow 0.65×</button></div></div>
                : block.skill === 'speaking' ? <div className="speaking-prompt"><p lang="de">{block.task?.tutorPrompt}</p><small>Respond naturally in two or three sentences.</small></div>
                : block.task?.stimulus ? <div className="passage" lang="de">{block.task.stimulus}</div> : null}
              {block.phase === 'answering' && <form onSubmit={submitActivity}>
                {block.assisted && block.teaching && <aside className="hint" role="status"><Lightbulb size={19} /><div><p>{block.teaching.explanation}</p>{block.reading && <p lang="de">{block.teaching.example}</p>}</div></aside>}
                {block.skill === 'speaking' && <><div className="recording-controls"><button className={recording ? 'record-button recording' : 'record-button'} type="button" disabled={disabled} onClick={() => void toggleRecording()}>{recording ? <Square size={17} fill="currentColor" /> : <Mic size={19} />}{recording ? 'Stop recording' : recordedAudio ? 'Record again' : 'Record answer'}</button><small>{recording ? 'Listening… speak now, then press Stop.' : 'Record up to 30 seconds. Your audio is assessed, then discarded.'}</small></div>{recordedAudioUrl && <div className="recording-preview"><span>Your recording</span><audio controls src={recordedAudioUrl} /></div>}</>}
                <label className="answer-label" htmlFor="answer">{block.skill === 'speaking' ? 'Optional transcript or notes' : 'Answer'}</label>
                {block.skill === 'writing' || block.skill === 'speaking'
                  ? <textarea ref={element => { answerInput.current = element }} className="answer-input" id="answer" name="answer" rows={4} autoComplete="off" maxLength={2000} value={answer} onChange={e => setAnswer(e.target.value)} disabled={disabled} />
                  : <input ref={element => { answerInput.current = element }} className="answer-input" id="answer" name="answer" autoComplete="off" maxLength={2000} value={answer} onChange={e => setAnswer(e.target.value)} disabled={disabled} />}
                <div className="german-keys" aria-label="German characters">{['ä', 'ö', 'ü', 'ß', 'Ä', 'Ö', 'Ü'].map(character => <button type="button" key={character} disabled={disabled} onClick={() => insertGermanCharacter(character)} aria-label={`Insert ${character}`}>{character}</button>)}</div>
                {speechError && <p className="speech-error" role="status">{speechError}</p>}
                <div className="draft-status">{answer && answer !== block.draft ? 'Unsaved draft' : block.draft ? 'Draft saved' : '\u00a0'}</div>
                <div className="actions"><button className="primary" disabled={disabled || recording || (!answer.trim() && !recordedAudio)} type="submit">{busy ? 'Checking…' : 'Check'}</button>{block.teaching && <button className="text-button" type="button" disabled={disabled || block.assisted} onClick={() => act('hint')}><Lightbulb size={17} />Hint</button>}</div>
              </form>}
              {block.phase === 'feedback' && block.feedback && <div className="feedback" role="status">
                <h2>{block.feedback.tone === 'success' ? <><Check size={20} />Correct</> : block.feedback.title}</h2>
                <p>{block.feedback.message}</p>
                {block.feedback.example && <p className="feedback-example" lang="de">{block.feedback.example}</p>}
                {block.feedback.assisted && <small>Supported practice</small>}
                {block.feedback.tone !== 'success' && <div className="actions">
                  <button className="primary" disabled={disabled} onClick={() => act(block.hasMore ? 'advance' : 'continue')}>{block.hasMore ? 'Next' : 'Continue lesson'}</button>
                  {!block.hasMore && <button className="secondary" disabled={disabled} onClick={() => act('finish', {}, 'home')}>Finish</button>}
                </div>}
                {block.feedback.tone === 'success' && <small>Moving to the next question…</small>}
              </div>}
            </>}
            {block.hasMore && <button className="text-button smaller" disabled={disabled} onClick={() => act('smaller')}>Make lesson shorter</button>}
          </div>}
        </section>}

        {path === '/vocabulary' && concepts && <section className="reference"><h1 ref={heading} tabIndex={-1}>Vocabulary</h1><ul className="word-list">{concepts.vocabulary.map(w => <li key={w.id}><div><strong lang="de">{w.form}</strong><span>{w.meaning}</span></div><div className="plural"><span>Plural</span><span lang="de">{w.plural}</span></div></li>)}</ul></section>}
        {path === '/grammar' && concepts && <section className="reference"><h1 ref={heading} tabIndex={-1}>Grammar</h1>{concepts.grammar.map(g => <article key={g.id} className="grammar-item"><h2>{g.title}</h2><p>{g.description}</p></article>)}</section>}

        {!['/', '/lessons', '/grammar', '/vocabulary'].includes(path) && !isLesson && !isIntroduction && <button className="primary" onClick={() => go('/')}>Home</button>}
      </>}
    </main>
    <nav className="bottom-nav" aria-label="Main navigation">
      <div className="bottom-nav-inner">
        <button className={!isChecklist && !isIntroduction ? 'active' : ''} onClick={() => void navigate('/')} aria-current={!isChecklist && !isIntroduction ? 'page' : undefined}><BookOpen size={23} /><span>Learn</span></button>
        <button className={isChecklist || isIntroduction ? 'active' : ''} onClick={() => void navigate('/lessons')} aria-current={isChecklist || isIntroduction ? 'page' : undefined}><ListChecks size={23} /><span>Lessons</span></button>
      </div>
    </nav>
  </>
}

createRoot(document.getElementById('root')!).render(<AuthGate>{actions => <App {...actions}/>}</AuthGate>)
