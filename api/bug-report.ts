/**
 * POST /api/bug-report: the game's only server piece (Vercel function).
 *
 * It takes a bug report the player chose to send, checks and trims it, and opens a GitHub issue
 * labelled `bug-report` in GITHUB_REPO using GITHUB_TOKEN. Nothing is stored here: no database,
 * no logs of reports, and the sender's IP address is used only, salted and hashed, as the key of
 * an in-memory rate limit that disappears with the function instance. Unknown fields are dropped,
 * and email addresses and IP addresses found in the free text are blanked out before the issue
 * is written.
 *
 * The player's text is shown as plain text (in a code block), so it cannot @mention anyone, link
 * out or load images under the owner's account. An attached save is gzipped and base64-encoded;
 * when it still does not fit the issue it follows as comments, and the answer says whether it
 * got there (`saveAttached`), so the game never claims a save was sent when it was not.
 *
 * Status codes: 201 sent; 204 CORS preflight; 400 invalid report; 403 origin not allowed;
 * 413 too large; 429 rate limited; 502 GitHub refused; 503 not configured (env vars missing).
 */
import { createHash, randomBytes } from 'node:crypto';
import { gzipSync } from 'node:zlib';
import { z } from 'zod';

/** Largest request body accepted, in bytes (a report with a mid-match save fits well inside). */
export const MAX_BODY_BYTES = 512 * 1024;
/** GitHub caps an issue body at 65536 characters; stay safely below it. */
export const MAX_ISSUE_BODY = 60_000;
export const RATE_LIMIT = { max: 5, windowMs: 10 * 60_000 } as const;
/** All senders together, per function instance (Vercel firewall rules can cap it further). */
export const GLOBAL_RATE_LIMIT = { max: 60, windowMs: 60 * 60_000 } as const;
/** GitHub caps a comment at 65536 characters too; a save that does not fit the issue goes in these. */
export const MAX_COMMENT_BODY = 60_000;
/** At most this many comments carry one save (about 340 KB of base64, far above a real save). */
export const MAX_SAVE_COMMENTS = 6;

/** Origins that may call the endpoint from a browser: the web build and the Android app's WebView. */
export function isAllowedOrigin(origin: string): boolean {
  return (
    origin === 'https://tankcommand.vercel.app' ||
    origin === 'https://localhost' ||
    origin === 'capacitor://localhost' ||
    /^http:\/\/(localhost|127\.0\.0\.1)(:\d{1,5})?$/.test(origin)
  );
}

const text = (max: number) => z.string().max(max);

export const reportSchema = z
  .object({
    message: text(4000).refine((value) => value.trim().length > 0, 'Describe the problem.'),
    version: z.string().regex(/^[0-9A-Za-z.+-]{1,32}$/),
    platform: z.enum(['web', 'android', 'ios']),
    device: z
      .object({
        userAgent: text(400),
        platform: text(64),
        language: text(35),
        screen: text(20),
      })
      .strip(),
    lastFreeze: text(300).nullable(),
    logs: z.array(text(500)).max(200),
    save: z.string().max(MAX_BODY_BYTES).nullable(),
  })
  .strip();

export type BugReportPayload = z.infer<typeof reportSchema>;

export type ValidationResult = { ok: true; report: BugReportPayload } | { ok: false; error: string };

export function validateReport(input: unknown): ValidationResult {
  const parsed = reportSchema.safeParse(input);
  if (!parsed.success) {
    const issue = parsed.error.issues[0];
    const where = issue?.path.join('.') || 'report';
    return { ok: false, error: `${where}: ${issue?.message ?? 'invalid'}` };
  }
  return { ok: true, report: parsed.data };
}

const EMAIL = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g;
// Not after a slash, dot or letter: "Chrome/131.0.0.0" in a user agent is a version, not an address.
const IPV4 = /(?<![\w/.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])/g;
const IPV6 = /\b(?:[0-9A-Fa-f]{1,4}:){4,7}[0-9A-Fa-f]{1,4}\b/g;

/** Blanks out anything in free text that could identify the sender (emails, IP addresses). */
export function scrub(value: string): string {
  return value.replace(EMAIL, '[email removed]').replace(IPV4, '[ip removed]').replace(IPV6, '[ip removed]');
}

/** Text that cannot break out of a Markdown code fence. */
function fenced(value: string): string {
  return value.replace(/```/g, '`\u200b``');
}

/** One line of text as an inline code span: no Markdown, links, images or @mentions. */
function inline(value: string): string {
  const flat = value.replace(/[\r\n]+/g, ' ').replace(/`/g, "'");
  return `\`${flat || ' '}\``;
}

/** A title that cannot @mention anyone (a zero-width space after every @). */
function quietTitle(value: string): string {
  return value.replace(/@/g, '@\u200b');
}

/** The save as gzip + base64: the repetitive JSON shrinks to a small fraction. */
export function packSave(save: string): string {
  return gzipSync(Buffer.from(save, 'utf8'), { level: 9 }).toString('base64');
}

const SAVE_HOWTO = 'Decode: copy the block into save.b64, then `base64 -d save.b64 | gunzip > save.json` and import it in Settings.';

function chunk(text: string, size: number): string[] {
  const parts: string[] = [];
  for (let at = 0; at < text.length; at += size) {
    parts.push(text.slice(at, at + size));
  }
  return parts;
}

export interface BuiltIssue {
  title: string;
  body: string;
  /** Comments to post after the issue (a save too big for the body), in order. */
  comments: string[];
  /** null: no save was sent. true: in the body or the comments. false: too big even for those. */
  saveAttached: boolean | null;
}

export function buildIssue(report: BugReportPayload): BuiltIssue {
  const message = scrub(report.message.trim());
  const firstLine = message.split('\n')[0] ?? '';
  const title = quietTitle(
    `Bug report (${report.platform} ${report.version}): ${firstLine.length > 60 ? `${firstLine.slice(0, 57)}...` : firstLine}`,
  );
  const head = [
    '### What went wrong',
    '',
    '```text',
    fenced(message),
    '```',
    '',
    '### App',
    '',
    `- Version: ${inline(report.version)}`,
    `- Platform: ${inline(report.platform)}`,
    `- Device: ${inline(scrub(report.device.userAgent))}`,
    `- Screen: ${inline(scrub(report.device.screen))} · Language: ${inline(scrub(report.device.language))} · ${inline(scrub(report.device.platform))}`,
    `- Last freeze: ${report.lastFreeze ? inline(scrub(report.lastFreeze)) : 'none'}`,
    '',
  ].join('\n');
  const tail = '\n\n_Sent from the in-game bug report. No IP address or account is stored._';
  let budget = MAX_ISSUE_BODY - head.length - tail.length;

  const sections: string[] = [];
  // Logs: newest lines are the useful ones, so keep the end when trimming.
  const logLines = report.logs.map(scrub);
  let logText = logLines.join('\n');
  const logBudget = Math.max(0, Math.floor(budget * 0.4));
  if (logText.length > logBudget) {
    logText = `[older lines trimmed]\n${logText.slice(logText.length - logBudget)}`;
  }
  const logs = `<details><summary>Log (${logLines.length} lines)</summary>\n\n\`\`\`\n${fenced(logText || 'No log lines.')}\n\`\`\`\n</details>`;
  sections.push(logs);
  budget -= logs.length;

  const comments: string[] = [];
  let saveAttached: boolean | null = null;
  if (report.save !== null) {
    const packed = packSave(report.save);
    const kb = `${Math.ceil(report.save.length / 1024)} KB, gzip + base64`;
    const inBody = `\n\n<details><summary>Save file (${kb})</summary>\n\n${SAVE_HOWTO}\n\n\`\`\`\n${packed}\n\`\`\`\n</details>`;
    if (inBody.length <= budget) {
      sections.push(inBody);
      saveAttached = true;
    } else {
      const parts = chunk(packed, MAX_COMMENT_BODY - 400);
      if (parts.length <= MAX_SAVE_COMMENTS) {
        sections.push(`\n\nSave file (${kb}) follows in ${parts.length} comment${parts.length === 1 ? '' : 's'}: join them in order. ${SAVE_HOWTO}`);
        parts.forEach((part, index) => {
          comments.push(`Save file, part ${index + 1} of ${parts.length}\n\n\`\`\`\n${part}\n\`\`\`\n`);
        });
        saveAttached = true;
      } else {
        sections.push(`\n\nSave file not attached: ${Math.ceil(report.save.length / 1024)} KB is too large even compressed.`);
        saveAttached = false;
      }
    }
  }
  return { title, body: `${head}\n${sections.join('')}${tail}`, comments, saveAttached };
}

export interface RateLimiter {
  /** True when the caller may send now (and counts this send). */
  take(ip: string, now: number): boolean;
}

/** A per-IP sliding window kept only in memory. Keys are salted hashes, never the raw address. */
export function createRateLimiter(limit: { max: number; windowMs: number } = RATE_LIMIT): RateLimiter {
  const salt = randomBytes(16).toString('hex');
  const hits = new Map<string, number[]>();
  return {
    take(ip, now) {
      const key = createHash('sha256').update(salt).update(ip).digest('hex');
      if (hits.size > 5000) {
        for (const [other, times] of hits) {
          if (times.every((time) => now - time >= limit.windowMs)) {
            hits.delete(other);
          }
        }
      }
      const recent = (hits.get(key) ?? []).filter((time) => now - time < limit.windowMs);
      if (recent.length >= limit.max) {
        hits.set(key, recent);
        return false;
      }
      recent.push(now);
      hits.set(key, recent);
      return true;
    },
  };
}

export interface HandlerDeps {
  env: () => { token?: string; repo?: string };
  fetch: typeof fetch;
  now: () => number;
  limiter: RateLimiter;
  /** One shared window for every sender (key "all"); left out, there is no overall cap. */
  globalLimiter?: RateLimiter;
}

function clientIp(request: Request): string {
  const forwarded = request.headers.get('x-forwarded-for')?.split(',')[0]?.trim();
  return forwarded || request.headers.get('x-real-ip') || 'unknown';
}

function corsHeaders(request: Request): Record<string, string> {
  const origin = request.headers.get('origin');
  const headers: Record<string, string> = { Vary: 'Origin' };
  if (origin && isAllowedOrigin(origin)) {
    headers['Access-Control-Allow-Origin'] = origin;
    headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS';
    headers['Access-Control-Allow-Headers'] = 'Content-Type';
    headers['Access-Control-Max-Age'] = '86400';
  }
  return headers;
}

function json(request: Request, status: number, body: Record<string, unknown>): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store', ...corsHeaders(request) },
  });
}

/** Posts the save comments under the new issue; true only when every part got there. */
async function postComments(
  created: Response,
  comments: string[],
  post: (issueNumber: number, body: string) => Promise<Response>,
): Promise<boolean> {
  let issueNumber: unknown;
  try {
    issueNumber = ((await created.json()) as { number?: unknown }).number;
  } catch {
    return false;
  }
  if (typeof issueNumber !== 'number') {
    return false;
  }
  for (const comment of comments) {
    try {
      if (!(await post(issueNumber, comment)).ok) {
        return false;
      }
    } catch {
      return false;
    }
  }
  return true;
}

export function createHandlers(deps: HandlerDeps): {
  OPTIONS: (request: Request) => Response;
  POST: (request: Request) => Promise<Response>;
} {
  return {
    OPTIONS(request) {
      const origin = request.headers.get('origin');
      if (origin && !isAllowedOrigin(origin)) {
        return new Response(null, { status: 403, headers: { Vary: 'Origin' } });
      }
      return new Response(null, { status: 204, headers: corsHeaders(request) });
    },

    async POST(request) {
      const origin = request.headers.get('origin');
      if (origin && !isAllowedOrigin(origin)) {
        return json(request, 403, { error: 'origin_not_allowed' });
      }
      const { token, repo } = deps.env();
      if (!token || !repo || !/^[\w.-]+\/[\w.-]+$/.test(repo)) {
        return json(request, 503, { error: 'not_configured' });
      }
      const declared = Number(request.headers.get('content-length') ?? '0');
      if (Number.isFinite(declared) && declared > MAX_BODY_BYTES) {
        return json(request, 413, { error: 'too_large' });
      }
      const raw = await request.text();
      if (new TextEncoder().encode(raw).length > MAX_BODY_BYTES) {
        return json(request, 413, { error: 'too_large' });
      }
      let parsed: unknown;
      try {
        parsed = JSON.parse(raw);
      } catch {
        return json(request, 400, { error: 'invalid_json' });
      }
      const result = validateReport(parsed);
      if (!result.ok) {
        return json(request, 400, { error: 'invalid_report', detail: result.error });
      }
      // Counted only for well-formed reports, so a player whose first try was rejected can retry.
      const now = deps.now();
      if (!deps.limiter.take(clientIp(request), now) || (deps.globalLimiter && !deps.globalLimiter.take('all', now))) {
        return json(request, 429, { error: 'rate_limited' });
      }
      const issue = buildIssue(result.report);
      const github = (path: string, body: Record<string, unknown>): Promise<Response> =>
        deps.fetch(`https://api.github.com/repos/${repo}/${path}`, {
          method: 'POST',
          headers: {
            Accept: 'application/vnd.github+json',
            Authorization: `Bearer ${token}`,
            'Content-Type': 'application/json',
            'User-Agent': 'tankcommand-bug-report',
            'X-GitHub-Api-Version': '2022-11-28',
          },
          body: JSON.stringify(body),
        });
      let response: Response;
      try {
        response = await github('issues', { title: issue.title, body: issue.body, labels: ['bug-report'] });
      } catch {
        return json(request, 502, { error: 'github_unreachable' });
      }
      if (!response.ok) {
        return json(request, 502, { error: 'github_error', status: response.status });
      }
      let saveAttached = issue.saveAttached;
      if (issue.comments.length > 0) {
        saveAttached = await postComments(response, issue.comments, (number, body) => github(`issues/${number}/comments`, { body }));
      }
      return json(request, 201, { status: 'sent', saveAttached });
    },
  };
}

const handlers = createHandlers({
  env: () => ({ token: process.env.GITHUB_TOKEN, repo: process.env.GITHUB_REPO }),
  fetch: (input, init) => fetch(input, init),
  now: () => Date.now(),
  limiter: createRateLimiter(),
  globalLimiter: createRateLimiter(GLOBAL_RATE_LIMIT),
});

export const OPTIONS = handlers.OPTIONS;
export const POST = handlers.POST;
