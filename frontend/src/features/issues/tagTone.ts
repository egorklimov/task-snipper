const indigo = 'border-[#7e92e8] bg-[#d2ddff] text-[#202887]'
const rose = 'border-[#d47c9a] bg-[#ffd5e4] text-[#881d3f]'
const slate = 'border-[#aab6cb] bg-[#e6ebf4] text-[#334c70]'
const amber = 'border-[#c89a42] bg-[#ffe2ae] text-[#6d3905]'
const sky = 'border-[#6db2cd] bg-[#c6eefa] text-[#084c68]'
const violet = 'border-[#ad85dd] bg-[#ecd9ff] text-[#572484]'

const common = new Map([
  ['feature', indigo], ['bug', rose], ['fix', slate], ['support', amber],
])
const custom = [indigo, slate, sky, violet]

export function tagTone(tag: string) {
  const name = tag.trim().toLowerCase()
  const tone = common.get(name)
  if (tone) return tone

  let index = 0
  for (const letter of name) index = (index * 31 + (letter.codePointAt(0) ?? 0)) % custom.length
  return custom[index]
}
