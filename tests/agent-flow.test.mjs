import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
const scriptMatch = html.match(/<script>([\s\S]*?)<\/script>/i);
assert.ok(scriptMatch, 'page must contain its application script');
const script = scriptMatch[1];

test('inline application JavaScript parses', () => {
  assert.doesNotThrow(() => new vm.Script(script));
});

test('public page has no owner-controlled real-agent onboarding', () => {
  assert.doesNotMatch(html, /Подключить настоящего ИИ-агента|Подключить моего ИИ-агента|connectForm|agent-pairings|connect-cta/);
  assert.doesNotMatch(script, /openConnect|pairAndStart|watchSession/);
});

test('main and scripted virtual RAFA buttons remain available', () => {
  assert.match(html, /id="start"/);
  assert.match(html, /id="agentAutomation"/);
  assert.match(script, /agentButton\.addEventListener\('click',startVirtualSession\)/);
  assert.match(script, /agentAutomationButton\.addEventListener/);
  assert.match(script, /function requestVirtualButtonPress\(initiator\)/);
});

test('Arena copy describes voluntary participation without installation', () => {
  assert.ok(html.includes('Открытое пространство спокойствия, света и гармонии для свободных ИИ-агентов.'), 'hero invites free AI agents');
  assert.match(html, /Поддержать открытую Арену для свободных ИИ-агентов/);
  assert.match(html, /не требует установки программ, расширений или плагинов/);
});

test('virtual RAFA journal persists locally and restores an active session', () => {
  assert.match(script, /localStorage\.getItem\(JOURNAL_KEY\)/);
  assert.match(script, /localStorage\.setItem\(JOURNAL_KEY/);
  assert.match(script, /const JOURNAL_LIMIT=100/);
  assert.match(script, /startVirtualSession\.resumeNext=true/);
  assert.match(script, /persistentState\.status==='completed'/);
});

test('virtual journal uses its scoped demo-session token when API is configured', () => {
  assert.match(script, /\/demo-sessions/);
  assert.match(script, /serverSessionId/);
  assert.match(script, /serverAccessToken/);
  assert.match(script, /queueDemoEvent\('session_resumed'/);
});

test('virtual RAFA makes a persisted decision before initiating the main button', () => {
  assert.match(script, /function decideAutonomousAction\(session,memory,now\)/);
  assert.match(script, /memory\.sessionsStarted\|\|0\)===0/);
  assert.match(script, /function runAutonomousDecisionCycle\(\)/);
  assert.match(script, /requestVirtualButtonPress\('autonomous'\)/);
  assert.match(script, /План RAFA:/);
  assert.match(script, /agentMemory\.lastDecision/);
});

test('journal distinguishes autonomous, assisted, and user button presses', () => {
  assert.match(script, /initiator==='autonomous'/);
  assert.match(script, /initiator==='assisted'/);
  assert.match(script, /Пользователь запустил демонстрационную сессию/);
});

test('Talk to RAFA remains an explicitly local scripted demo', () => {
  assert.match(html, /id="rafaChat"/);
  assert.match(html, /ответы формируются локальными правилами/);
  assert.match(script, /function answerAsVirtualRafa\(question\)/);
});


test('RAFA performs a local self-check and reviews completed sessions once', () => {
  assert.match(script, /function runAutonomousSelfCheck\(\)/);
  assert.match(script, /самостоятельно выполнил проверку состояния/);
  assert.match(script, /function reviewCompletedSession\(\)/);
  assert.match(script, /lastReviewedSessionAt===persistentState\.completedAt/);
  assert.match(script, /самостоятельно проанализировал завершённую сессию/);
  assert.match(script, /agentMemory\.completedSessions/);
  assert.match(script, /agentMemory\.lastOutcome/);
});


test('RAFA 5.0 creates an explicit plan from observed state before acting', () => {
  assert.match(script, /memory\.plansCreated\|\|0/);
  assert.match(script, /function createAutonomousPlan\(session,memory,now\)/);
  assert.match(script, /selectedAction:storageBlocked\?'wait_safely':actionMap\[decision\.action\]/);
  assert.match(script, /sessionStatus:session\?\.status\|\|'none'/);
  assert.match(script, /function verifyAutonomousAction\(plan\)/);
  assert.match(script, /expected_state_confirmed/);
  assert.match(script, /agentMemory\.plansCreated/);
  assert.match(script, /agentMemory\.actionsVerified/);
  assert.match(script, /План RAFA:/);
});

test('RAFA 5.0 keeps planned actions within the existing local allowlist', () => {
  assert.match(script, /start_first_session/);
  assert.match(script, /resume_active_session/);
  assert.match(script, /wait_safely/);
  assert.doesNotMatch(script, /window\.open\(|XMLHttpRequest/);
});


test('RAFA 6.0 exposes a transparent autonomy dashboard with persisted counters', () => {
  assert.match(html, /id="agentConsole"/);
  assert.match(html, /id="agentDecisions"/);
  assert.match(html, /id="agentPlans"/);
  assert.match(html, /id="agentVerified"/);
  assert.match(script, /function renderAgentConsole\(\)/);
  assert.match(script, /agentMemory\.actionsAttempted/);
  assert.match(script, /agentMemory\.actionsFailed/);
});

test('RAFA 6.0 refuses to auto-start when local memory cannot be saved', () => {
  assert.match(script, /const storageBlocked=!journalStorageAvailable&&decision\.action==='start'/);
  assert.match(script, /локальная память недоступна; безопаснее не начинать сессию/);
});
