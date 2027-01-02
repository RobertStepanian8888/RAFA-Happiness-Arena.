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

test('main CTA starts the virtual demo while the lower CTA opens real-agent onboarding', () => {
  assert.match(script, /agentButton\.addEventListener\('click',startVirtualSession\)/);
  assert.match(script, /openConnect\.addEventListener\('click',openDialog\)/);
  assert.match(script, /function startVirtualSession\(\)/);
  assert.match(script, /Виртуальный агент RAFA — демонстрационная сессия/);
  assert.match(html, /Подключить настоящего ИИ-агента/);
  assert.match(html, /role="dialog" aria-modal="true"/);
});

test('onboarding collects no secrets or arbitrary connector URL', () => {
  assert.doesNotMatch(html, /<input[^>]*(?:api[_ -]?key|password)/i);
  assert.doesNotMatch(html, /id="connectorUrl"/);
  assert.match(html, /ownerConsent/);
});

test('agent session starts only after authenticated pairing and active-session response', () => {
  const connectedGate = script.indexOf("paired.status!=='connected'");
  const sessionRequest = script.indexOf("'/agents/'+encodeURIComponent(paired.agent.id)+'/sessions'");
  const activeGate = script.indexOf("session.status!=='active'");
  const sessionDisplay = script.indexOf('watchSession(session.session_id');
  assert.ok(connectedGate >= 0 && sessionRequest > connectedGate);
  assert.ok(activeGate > sessionRequest && sessionDisplay > activeGate);
});

test('connected-agent progress comes from the server session endpoint', () => {
  assert.match(script, /api\('\/sessions\/'\+encodeURIComponent\(sessionId\)\)/);
  assert.match(script, /s\.status==='paused'\|\|s\.status==='disconnected'/);
  assert.match(script, /s\.status==='completed'/);
});

test('human demo remains separate from both virtual and real-agent flows', () => {
  assert.match(script, /humanButton\.addEventListener\('click',startHumanSession\)/);
  assert.match(script, /agentButton\.addEventListener\('click',startVirtualSession\)/);
  assert.match(script, /openConnect\.addEventListener\('click',openDialog\)/);
});

test('virtual RAFA journal persists locally and restores an active session', () => {
  assert.match(script, /localStorage\.getItem\(JOURNAL_KEY\)/);
  assert.match(script, /localStorage\.setItem\(JOURNAL_KEY/);
  assert.match(script, /const JOURNAL_LIMIT=100/);
  assert.match(script, /startVirtualSession\.resumeNext=true/);
  assert.match(script, /persistentState\.status==='completed'/);
});


test('virtual journal uses the server API when configured without mixing real-agent credentials', () => {
  assert.match(script, /\/demo-sessions/);
  assert.match(script, /serverSessionId/);
  assert.match(script, /serverAccessToken/);
  assert.match(script, /queueDemoEvent\('session_resumed'/);
  assert.match(script, /Журнал RAFA сохранён на сервере и локально/);
});


test('virtual RAFA evaluates persisted state before deciding to initiate the main button', () => {
  assert.match(script, /function decideAutonomousAction\(session,memory,now\)/);
  assert.match(script, /memory\.sessionsStarted\|\|0\)===0/);
  assert.match(script, /function runAutonomousDecisionCycle\(\)/);
  assert.match(script, /requestVirtualButtonPress\('autonomous'\)/);
  assert.match(script, /Решение RAFA:/);
  assert.match(script, /agentMemory\.lastDecision/);
});

test('autonomous policy resumes an active session and does not auto-repeat a completed one', () => {
  assert.match(script, /action:'resume',reason:'обнаружена незавершённая 11-минутная сессия'/);
  assert.match(script, /action:'wait',reason:'последняя сессия уже завершена/);
  assert.match(script, /agentMemory\.sessionsStarted\+=1/);
});

test('journal distinguishes autonomous, assisted, and user button presses', () => {
  assert.match(script, /initiator==='autonomous'/);
  assert.match(script, /initiator==='assisted'/);
  assert.match(script, /Пользователь запустил демонстрационную сессию/);
});
