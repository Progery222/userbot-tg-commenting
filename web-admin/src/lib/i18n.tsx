import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type Locale = "ru" | "en";

const STORAGE_KEY = "userbot-locale";

const dict: Record<Locale, Record<string, string>> = {
  en: {
    "app.title": "Userbot Stand",
    "common.refresh": "Refresh",
    "common.adminToken": "Admin Token",
    "common.adminTokenPlaceholder": "X-Admin-Token",
    "nav.dashboard": "Dashboard",
    "nav.accounts": "Accounts & Auth",
    "nav.proxies": "Proxies",
    "nav.scenarios": "Scenarios",
    "nav.approvalQueue": "Approval Queue",
    "nav.rules": "Logic Builder",
    "nav.targets": "Channels",
    "nav.systemLogs": "System Logs",
    "lang.switch": "Language",
    "lang.ru": "Русский",
    "lang.en": "English",
    "common.loading": "Loading...",
    "common.error": "Error loading data",
    "common.create": "Create",
    "common.cancel": "Cancel",
    "common.done": "Done",
    "common.yes": "Yes",
    "common.no": "No",
    "scenarios.title": "Scenarios",
    "scenarios.subtitle": "Manage automation scenarios, channels, and linked accounts.",
    "scenarios.createButton": "Create Scenario",
    "scenarios.createTitle": "Create New Scenario",
    "scenarios.createDesc": "Configure a new scenario with target channels and assigned accounts.",
    "scenarios.name": "Name",
    "scenarios.namePlaceholder": "My Scenario",
    "scenarios.prompt": "LLM prompt (system)",
    "scenarios.reassign": "Reassign publish to another scenario account on long flood wait",
    "scenarios.reactionCount": "Reaction Count",
    "scenarios.publishDelay": "Publish Delay (seconds)",
    "scenarios.channelIds": "Channel IDs",
    "scenarios.channelIdsPlaceholder": "Enter one channel ID per line",
    "scenarios.channelIdsHint": "One Telegram channel ID per line.",
    "scenarios.accounts": "Accounts",
    "scenarios.noAccounts": "No accounts available.",
    "scenarios.successTitle": "Scenario created successfully",
    "scenarios.successDesc": "The scenario has been added and is ready to use.",
    "scenarios.failed": "Failed to create scenario",
    "scenarios.loadingMsg": "Loading scenarios...",
    "scenarios.listTitle": "Scenarios",
    "scenarios.empty": "No scenarios configured yet.",
    "scenarios.configured": "configured",
    "scenarios.colReactions": "Reactions",
    "scenarios.colDelay": "Delay (s)",
    "scenarios.colChannels": "Channels",
    "scenarios.colFloodReassign": "Flood reassign",
    "scenarios.noTargets": "No channels registered yet — add one in the Channels page first.",
    "scenarios.approvalRequired": "Manual approval before publishing each comment",
    "scenarios.editTitle": "Edit scenario",
    "scenarios.editDesc": "Update channels, accounts, and behavior for this scenario.",
    "scenarios.successUpdated": "Scenario updated successfully",
    "scenarios.successDescUpdated": "Your changes have been saved.",
    "scenarios.saveFailed": "Failed to save scenario",
    "scenarios.colActions": "Actions",
    "scenarios.edit": "Edit",
    "scenarios.saveChanges": "Save changes",
    "scenarios.scenarioActive": "Scenario is active (automation uses it)",
    "scenarios.quickPlainGroup": "Plain group / test: react to every new message",
    "scenarios.quickPlainGroupHint":
      "Turn off for a channel-linked discussion (only channel-synced post roots).",
    "targets.title": "Channels",
    "targets.subtitle": "Register Telegram channels to listen to and configure their discussion groups.",
    "targets.createButton": "Add channel",
    "targets.createTitle": "Add new channel",
    "targets.createDesc":
      "Channel id and optional @username. You can skip discussion id and click «Resolve discussion» in the table after the channel is saved.",
    "targets.titleField": "Title",
    "targets.titlePlaceholder": "My news channel",
    "targets.channelId": "Channel ID",
    "targets.channelIdHint": "Telegram numeric channel id, e.g. -1001234567890.",
    "targets.username": "Username (optional)",
    "targets.usernameHint": "Public @username — used for auto-join.",
    "targets.discussionId": "Discussion chat ID",
    "targets.discussionIdHint":
      "Optional if the channel has linked comments and you use «Resolve discussion».",
    "targets.discussionTitle": "Discussion title",
    "targets.discussionTitlePlaceholder": "Comments group",
    "targets.autoJoin": "Subscribe one of the bot accounts now",
    "targets.autoJoinHint": "The selected account will join the channel via @username (or invite link in the channel id).",
    "targets.joinAccount": "Account to subscribe",
    "targets.joinAccountPlaceholder": "Select account…",
    "targets.successTitle": "Channel registered",
    "targets.successDesc": "The listener will pick it up within 15 seconds.",
    "targets.failed": "Failed to register channel",
    "targets.loadingMsg": "Loading channels...",
    "targets.listTitle": "Registered channels",
    "targets.empty": "No channels registered yet.",
    "targets.configured": "channels configured",
    "targets.colTitle": "Title",
    "targets.colChannelId": "Channel ID",
    "targets.colUsername": "Username",
    "targets.colStatus": "Status",
    "targets.colActions": "Actions",
    "targets.resolveDiscussion": "Resolve discussion",
    "targets.resolveDiscussionHint":
      "Uses Telegram API (GetFullChannel): saves linked discussion chat id for this channel. Pick a connected account.",
    "targets.resolveAccount": "Account for lookup",
    "targets.resolveRunning": "Resolving…",
    "targets.resolveNeedAccount": "Select a connected account first.",
  },
  ru: {
    "app.title": "Userbot Стенд",
    "common.refresh": "Обновить",
    "common.adminToken": "Админ-токен",
    "common.adminTokenPlaceholder": "X-Admin-Token",
    "nav.dashboard": "Панель",
    "nav.accounts": "Аккаунты и авторизация",
    "nav.proxies": "Прокси",
    "nav.scenarios": "Сценарии",
    "nav.approvalQueue": "Очередь подтверждения",
    "nav.rules": "Конструктор правил",
    "nav.targets": "Каналы",
    "nav.systemLogs": "Системные логи",
    "lang.switch": "Язык",
    "lang.ru": "Русский",
    "lang.en": "English",
    "common.loading": "Загрузка...",
    "common.error": "Ошибка загрузки данных",
    "common.create": "Создать",
    "common.cancel": "Отмена",
    "common.done": "Готово",
    "common.yes": "Да",
    "common.no": "Нет",
    "scenarios.title": "Сценарии",
    "scenarios.subtitle": "Управление сценариями автоматизации, каналами и привязанными аккаунтами.",
    "scenarios.createButton": "Создать сценарий",
    "scenarios.createTitle": "Новый сценарий",
    "scenarios.createDesc": "Настройте сценарий с целевыми каналами и привязанными аккаунтами.",
    "scenarios.name": "Название",
    "scenarios.namePlaceholder": "Мой сценарий",
    "scenarios.prompt": "Промпт для LLM (system)",
    "scenarios.reassign": "Переназначать публикацию на другой аккаунт при долгом FloodWait",
    "scenarios.reactionCount": "Количество реакций",
    "scenarios.publishDelay": "Задержка публикации (сек)",
    "scenarios.channelIds": "ID каналов",
    "scenarios.channelIdsPlaceholder": "По одному ID канала в строке",
    "scenarios.channelIdsHint": "Один Telegram channel_id в каждой строке.",
    "scenarios.accounts": "Аккаунты",
    "scenarios.noAccounts": "Нет доступных аккаунтов.",
    "scenarios.successTitle": "Сценарий успешно создан",
    "scenarios.successDesc": "Сценарий добавлен и готов к использованию.",
    "scenarios.failed": "Не удалось создать сценарий",
    "scenarios.loadingMsg": "Загрузка сценариев...",
    "scenarios.listTitle": "Сценарии",
    "scenarios.empty": "Сценариев пока нет.",
    "scenarios.configured": "сценариев настроено",
    "scenarios.colReactions": "Реакции",
    "scenarios.colDelay": "Задержка (с)",
    "scenarios.colChannels": "Каналы",
    "scenarios.colFloodReassign": "Перевод при flood",
    "scenarios.noTargets": "Каналы пока не добавлены — сначала зарегистрируйте их на странице «Каналы».",
    "scenarios.approvalRequired": "Подтверждать каждый комментарий вручную перед публикацией",
    "scenarios.editTitle": "Редактировать сценарий",
    "scenarios.editDesc": "Измените каналы, аккаунты и поведение для этого сценария.",
    "scenarios.successUpdated": "Сценарий успешно обновлён",
    "scenarios.successDescUpdated": "Изменения сохранены.",
    "scenarios.saveFailed": "Не удалось сохранить сценарий",
    "scenarios.colActions": "Действия",
    "scenarios.edit": "Редактировать",
    "scenarios.saveChanges": "Сохранить",
    "scenarios.scenarioActive": "Сценарий активен (автоматизация его использует)",
    "scenarios.quickPlainGroup": "Обычная группа / тест: реагировать на каждое сообщение",
    "scenarios.quickPlainGroupHint":
      "Снимите, если это discussion канала (только корни постов, опубликованные каналом).",
    "targets.title": "Каналы",
    "targets.subtitle": "Зарегистрируйте Telegram-каналы, под постами которых будут писаться комментарии.",
    "targets.createButton": "Добавить канал",
    "targets.createTitle": "Новый канал",
    "targets.createDesc":
      "ID канала и при необходимости @username. ID discussion можно не указывать — после сохранения нажмите «Найти discussion» в таблице.",
    "targets.titleField": "Название",
    "targets.titlePlaceholder": "Мой канал новостей",
    "targets.channelId": "ID канала",
    "targets.channelIdHint": "Числовой Telegram channel_id, например -1001234567890.",
    "targets.username": "Username (необязательно)",
    "targets.usernameHint": "Публичный @username — используется для автоподписки.",
    "targets.discussionId": "ID discussion-чата",
    "targets.discussionIdHint":
      "Необязательно, если у канала есть комментарии и вы нажимаете «Найти discussion».",
    "targets.discussionTitle": "Название обсуждения",
    "targets.discussionTitlePlaceholder": "Группа комментариев",
    "targets.autoJoin": "Подписать один из аккаунтов на канал",
    "targets.autoJoinHint": "Выбранный аккаунт подпишется по @username (или по invite-ссылке в поле ID канала).",
    "targets.joinAccount": "Аккаунт для подписки",
    "targets.joinAccountPlaceholder": "Выберите аккаунт…",
    "targets.successTitle": "Канал зарегистрирован",
    "targets.successDesc": "Listener подхватит его в течение 15 секунд.",
    "targets.failed": "Не удалось зарегистрировать канал",
    "targets.loadingMsg": "Загрузка каналов...",
    "targets.listTitle": "Зарегистрированные каналы",
    "targets.empty": "Каналы пока не добавлены.",
    "targets.configured": "каналов настроено",
    "targets.colTitle": "Название",
    "targets.colChannelId": "ID канала",
    "targets.colUsername": "Username",
    "targets.colStatus": "Статус",
    "targets.colActions": "Действия",
    "targets.resolveDiscussion": "Найти discussion",
    "targets.resolveDiscussionHint":
      "Через Telegram API (linked_chat): сохранит id группы обсуждений канала. Нужен подключённый аккаунт.",
    "targets.resolveAccount": "Аккаунт для запроса",
    "targets.resolveRunning": "Запрос…",
    "targets.resolveNeedAccount": "Сначала выберите подключённый аккаунт.",
  },
};

interface I18nContextValue {
  locale: Locale;
  setLocale: (next: Locale) => void;
  t: (key: string) => string;
}

const I18nContext = createContext<I18nContextValue | null>(null);

function readInitialLocale(): Locale {
  if (typeof window === "undefined") return "ru";
  const stored = window.localStorage.getItem(STORAGE_KEY);
  if (stored === "ru" || stored === "en") return stored;
  const browser = (window.navigator.language || "").toLowerCase();
  return browser.startsWith("ru") ? "ru" : "en";
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>(readInitialLocale);

  useEffect(() => {
    if (typeof window !== "undefined") {
      window.localStorage.setItem(STORAGE_KEY, locale);
      document.documentElement.lang = locale;
    }
  }, [locale]);

  const setLocale = (next: Locale) => setLocaleState(next);
  const t = (key: string) => dict[locale][key] ?? dict.en[key] ?? key;

  return (
    <I18nContext.Provider value={{ locale, setLocale, t }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used within <I18nProvider>");
  return ctx;
}

export function useT() {
  return useI18n().t;
}
