import { computed, reactive } from "vue";

// 发送过程中切走再切回时，原请求和新挂载的输入框仍对应同一条草稿。
const drafts = reactive(new Map<string, string>());

export function useSteerDraft(taskId: string) {
  const key = "agentos.steer." + taskId;
  return computed({
    get: () => drafts.get(key) ?? sessionStorage.getItem(key) ?? "",
    set(value: string) {
      if (value) {
        drafts.set(key, value);
        sessionStorage.setItem(key, value);
      } else {
        sessionStorage.removeItem(key);
        drafts.set(key, "");
      }
    },
  });
}
