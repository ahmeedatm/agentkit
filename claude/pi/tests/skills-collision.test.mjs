// node --test: two Claude buckets with the same name must not reach pi.
import assert from 'node:assert/strict'
import * as fs from 'node:fs'
import * as os from 'node:os'
import * as path from 'node:path'
import { test } from 'node:test'

const { localSkillPaths, oneSkillPathPerName } = await import('../extensions/skills.ts')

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
