// node --test: two Claude buckets with the same name must not reach pi.
import assert from 'node:assert/strict'
import * as fs from 'node:fs'
import * as os from 'node:os'
import * as path from 'node:path'
import { test } from 'node:test'

const { default: skillsExtension, localSkillPaths, oneSkillPathPerName } = await import('../extensions/skills.ts')

const skillFile = (dir, name, description) => {
  fs.mkdirSync(dir, { recursive: true })
  const filePath = path.join(dir, 'SKILL.md')
  fs.writeFileSync(filePath, `---\nname: ${name}\ndescription: ${description}\n---\nbody\n`)
  return filePath
}

test('with equal mtime, the first path stays', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'skills-collision-'))
  const first = skillFile(path.join(root, 'a', 'docx'), 'docx', 'first copy')
  const second = skillFile(path.join(root, 'b', 'docx'), 'docx', 'second copy')
  const when = new Date('2026-01-01T00:00:00Z')
  fs.utimesSync(first, when, when)
  fs.utimesSync(second, when, when)
  assert.deepEqual(oneSkillPathPerName([{ name: 'docx', filePath: first }, { name: 'docx', filePath: second }]), [first])
})

test('two copies with the same name: the newest file, the unique skill stays', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'skills-collision-'))
  const older = skillFile(path.join(root, 'old-bucket', 'docx'), 'docx', 'older official skill')
  const newer = skillFile(path.join(root, 'new-bucket', 'docx'), 'docx', 'newer official skill')
  const personal = skillFile(path.join(root, 'old-bucket', 'about-me'), 'about-me', 'personal skill in one bucket only')
  fs.utimesSync(older, new Date('2026-01-01T00:00:00Z'), new Date('2026-01-01T00:00:00Z'))
  fs.utimesSync(newer, new Date('2026-06-01T00:00:00Z'), new Date('2026-06-01T00:00:00Z'))
  const paths = localSkillPaths([root], os.homedir())
  assert.equal(paths.filter((filePath) => filePath.endsWith(`${path.sep}docx${path.sep}SKILL.md`)).length, 1)
  assert.ok(paths.includes(newer))
  assert.ok(paths.includes(personal))
  assert.equal(paths.includes(older), false)
})

test('a skill pi already loaded is not handed over again', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'skills-collision-'))
  const product = skillFile(path.join(root, 'product'), 'product', 'also in ~/.agents/skills')
  const only = skillFile(path.join(root, 'only-claude'), 'only-claude', 'exists in Claude only')
  assert.deepEqual(localSkillPaths([root], os.homedir(), new Set(['product'])), [only])
  assert.deepEqual(localSkillPaths([root], os.homedir()).sort(), [only, product].sort())
})

test('a skipped skill does not come back through its diagnostics', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'skills-collision-'))
  skillFile(path.join(root, 'long'), 'long', 'x'.repeat(1100))
  assert.deepEqual(localSkillPaths([root], os.homedir(), new Set(['long'])), [])
})

test('resources_discover skips what pi lists as loaded, and only that', () => {
  const config = fs.mkdtempSync(path.join(os.tmpdir(), 'skills-collision-'))
  const product = skillFile(path.join(config, 'skills', 'product'), 'product', 'also in ~/.agents/skills')
  const previous = process.env.CLAUDE_CONFIG_DIR
  process.env.CLAUDE_CONFIG_DIR = config
  try {
    const discover = (commands) => {
      let handler
      skillsExtension({ on: (event, fn) => event === 'resources_discover' && (handler = fn), getCommands: () => commands })
      return handler({}, { cwd: config })?.skillPaths ?? []
    }
    assert.equal(discover([{ name: 'skill:product', source: 'skill' }]).includes(product), false)
    assert.ok(discover([{ name: 'product', source: 'prompt' }]).includes(product))
  } finally {
    if (previous === undefined) delete process.env.CLAUDE_CONFIG_DIR
    else process.env.CLAUDE_CONFIG_DIR = previous
  }
})
