import * as React from "react"
import { BookMarkedIcon, BotIcon, DownloadIcon, ListFilterIcon, MonitorIcon, MoonIcon, PanelLeftCloseIcon, PanelLeftOpenIcon, SettingsIcon, SunIcon, TablePropertiesIcon } from "lucide-react"

import { THEME_LABELS, type ThemeMode } from "@/lib/theme"

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar"

// Width of the icon rail: icons only, or icons with their names. App adds the
// difference to the sidebar width so the list next to it keeps its own width.
export const RAIL_COLLAPSED = 49  // --sidebar-width-icon (3rem) + its border
export const RAIL_OPEN = 184

export type Section = "screen" | "download" | "zotero" | "synthesis" | "settings"

export interface SidebarBadges {
  downloadCount?: number
  downloading?: boolean
  zoteroCount?: number
}

const sections: { id: Section; title: string; icon: React.ComponentType }[] = [
  { id: "screen", title: "筛选", icon: ListFilterIcon },
  { id: "download", title: "下载", icon: DownloadIcon },
  { id: "zotero", title: "Zotero", icon: BookMarkedIcon },
  { id: "synthesis", title: "分析归纳", icon: TablePropertiesIcon },
]
const settings = { id: "settings" as const, title: "设置", icon: SettingsIcon }  // at the foot of the rail

function RailItem({ item, active, railOpen, onSection, count, pulsing }: {
  item: { id: Section; title: string; icon: React.ComponentType }
  active: boolean
  railOpen: boolean
  onSection: (s: Section) => void
  count?: number
  pulsing?: boolean
}) {
  const showCount = typeof count === "number" && count > 0
  const countLabel = showCount ? (count > 99 ? "99+" : String(count)) : ""
  return (
    <SidebarMenuItem>
      <SidebarMenuButton tooltip={{ children: item.title, hidden: railOpen }} isActive={active} onClick={() => onSection(item.id)}
        className="relative h-10 gap-3 px-2.5 text-[15px] data-[active=true]:bg-primary/10 data-[active=true]:font-medium data-[active=true]:text-primary [&>svg]:size-[18px]">
        {active && <span className="absolute top-2.5 bottom-2.5 left-0 w-[3px] rounded-full bg-primary" />}
        <item.icon />
        <span className={railOpen ? "min-w-0 flex-1 truncate" : "sr-only"}>{item.title}</span>
        {railOpen && pulsing && (
          <span className="size-2 shrink-0 animate-pulse rounded-full bg-primary" aria-label="进行中" />
        )}
        {railOpen && showCount && (
          <span className="inline-flex h-5 min-w-5 shrink-0 items-center justify-center rounded-full bg-primary/15 px-1.5 text-[11px] font-medium text-primary tabular-nums">
            {countLabel}
          </span>
        )}
        {!railOpen && (pulsing || showCount) && (
          <span
            className={pulsing
              ? "absolute top-1.5 right-1.5 size-2 animate-pulse rounded-full bg-primary"
              : "absolute top-1 right-1 inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-primary px-1 text-[9px] leading-none font-medium text-primary-foreground tabular-nums"}
          >
            {pulsing ? null : countLabel}
          </span>
        )}
      </SidebarMenuButton>
    </SidebarMenuItem>
  )
}

/** Icon rail on the left (sections) plus a second column whose content the section decides. */
export function AppSidebar({
  section,
  onSection,
  railOpen,
  onRailOpen,
  badges,
  drawerOpen = false,
  onToggleDrawer,
  themeMode = "system",
  onCycleTheme,
  children,
  ...props
}: React.ComponentProps<typeof Sidebar> & {
  section: Section
  onSection: (s: Section) => void
  railOpen: boolean
  onRailOpen: (open: boolean) => void
  badges?: SidebarBadges
  drawerOpen?: boolean
  onToggleDrawer?: () => void
  themeMode?: ThemeMode
  onCycleTheme?: () => void
  children?: React.ReactNode  // none: the section has no list column (downloads)
}) {
  const ToggleIcon = railOpen ? PanelLeftCloseIcon : PanelLeftOpenIcon
  const ThemeIcon = themeMode === "light" ? SunIcon : themeMode === "dark" ? MoonIcon : MonitorIcon
  const themeLabel = `外观：${THEME_LABELS[themeMode]}`
  return (
    <Sidebar collapsible="icon" className="overflow-hidden *:data-[sidebar=sidebar]:flex-row" {...props}>
      <Sidebar collapsible="none" className="shrink-0 border-r transition-[width] duration-200 ease-linear"
        style={{ width: railOpen ? RAIL_OPEN : RAIL_COLLAPSED }}>
        <SidebarHeader>
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton size="lg" className="h-8 p-0 hover:bg-transparent" tooltip={{ children: "LitLoop", hidden: railOpen }}>
                <img src="/litloop-icon.svg" alt="" className="size-8 shrink-0 rounded-lg" />
                <span className={railOpen ? "truncate text-base font-semibold" : "sr-only"}>LitLoop</span>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarHeader>
        <SidebarContent>
          <SidebarGroup>
            <SidebarGroupContent>
              <SidebarMenu>
                {sections.map((s) => (
                  <RailItem
                    key={s.id}
                    item={s}
                    active={s.id === section}
                    railOpen={railOpen}
                    onSection={onSection}
                    count={s.id === "download" ? badges?.downloadCount : s.id === "zotero" ? badges?.zoteroCount : undefined}
                    pulsing={s.id === "download" ? badges?.downloading : false}
                  />
                ))}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        </SidebarContent>
        <SidebarFooter className="border-t">
          <SidebarMenu>
            {onToggleDrawer && (
              <SidebarMenuItem>
                <SidebarMenuButton
                  tooltip={{ children: "AI 助手（Ctrl+L）", hidden: railOpen }}
                  isActive={drawerOpen}
                  onClick={onToggleDrawer}
                  aria-label="AI 助手"
                  className="relative h-10 gap-3 px-2.5 text-[15px] data-[active=true]:bg-primary/10 data-[active=true]:font-medium data-[active=true]:text-primary [&>svg]:size-[18px]"
                >
                  {drawerOpen && <span className="absolute top-2.5 bottom-2.5 left-0 w-[3px] rounded-full bg-primary" />}
                  <BotIcon />
                  <span className={railOpen ? "min-w-0 flex-1 truncate" : "sr-only"}>AI 助手</span>
                  {railOpen && <kbd className="rounded border bg-muted px-1 py-0.5 font-mono text-[10px] text-muted-foreground">^L</kbd>}
                </SidebarMenuButton>
              </SidebarMenuItem>
            )}
            <RailItem item={settings} active={section === "settings"} railOpen={railOpen} onSection={onSection} />
            {onCycleTheme && (
              <SidebarMenuItem>
                <SidebarMenuButton
                  tooltip={{ children: themeLabel, hidden: railOpen }}
                  onClick={onCycleTheme}
                  aria-label={themeLabel}
                  className="h-10 gap-3 px-2.5 text-[15px] text-muted-foreground [&>svg]:size-[18px]"
                >
                  <ThemeIcon />
                  <span className={railOpen ? "truncate" : "sr-only"}>{themeLabel}</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
            )}
            <SidebarMenuItem>
              <SidebarMenuButton tooltip={{ children: railOpen ? "收起侧栏" : "展开侧栏", hidden: railOpen }} onClick={() => onRailOpen(!railOpen)}
                className="h-10 gap-3 px-2.5 text-[15px] text-muted-foreground [&>svg]:size-[18px]" aria-label={railOpen ? "收起侧栏" : "展开侧栏"}>
                <ToggleIcon />
                <span className={railOpen ? "truncate" : "sr-only"}>收起</span>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarFooter>
      </Sidebar>

      {children && (
        <Sidebar collapsible="none" className="hidden min-w-0 flex-1 md:flex">
          {children}
        </Sidebar>
      )}
    </Sidebar>
  )
}
