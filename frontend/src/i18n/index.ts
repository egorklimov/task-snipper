import { en } from './en'

export { Copy } from './keys'

type PhraseKey = keyof typeof en
type Placeholders<Text extends string> = Text extends `${string}{${infer Name}}${infer Rest}`
  ? Name | Placeholders<Rest>
  : never
type Variables<Key extends PhraseKey> = Record<Placeholders<(typeof en)[Key]>, string | number>

export function t<Key extends PhraseKey>(
  key: Key,
  ...[values]: [Placeholders<(typeof en)[NoInfer<Key>]>] extends [never] ? [] : [Variables<NoInfer<Key>>]
): string {
  const replacements = values as Record<string, string | number> | undefined
  return en[key].replace(/\{([a-zA-Z]+)\}/g, (match, name: string) => String(replacements?.[name] ?? match))
}
