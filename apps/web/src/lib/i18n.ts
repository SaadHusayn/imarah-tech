/**
 * Minimal i18n: all UI strings live in src/messages/<locale>.json (NFR-15).
 * English only in v1; adding Urdu = new JSON file + locale switch.
 */
import en from "@/messages/en.json";

type Messages = typeof en;

const messages: Messages = en;

type Join<K, P> = K extends string ? (P extends string ? `${K}.${P}` : never) : never;
type Paths<T> = T extends object
  ? { [K in keyof T]: T[K] extends object ? Join<K, Paths<T[K]>> : K }[keyof T]
  : never;

export type MessageKey = Paths<Messages>;

export function t(key: MessageKey): string {
  const value = key.split(".").reduce<unknown>((node, part) => {
    if (node && typeof node === "object") return (node as Record<string, unknown>)[part];
    return undefined;
  }, messages);
  return typeof value === "string" ? value : key;
}
