// Oregon Matchbook component types. Names and props follow shadcn/ui where a match exists.
import type { ReactNode } from "react";
export interface ButtonProps { variant?: "default" | "secondary" | "outline" | "ghost" | "link" | "destructive"; size?: "sm" | "default" | "lg"; href?: string; disabled?: boolean; onClick?: () => void; children: ReactNode; }
export interface InputProps { label?: string; optional?: boolean; help?: string; error?: string; type?: string; value?: string; placeholder?: string; id?: string; }
export interface SelectProps { label?: string; optional?: boolean; help?: string; error?: string; options: Array<string | { value: string; label: string }>; value?: string; id?: string; }
export interface DialogProps { titleId: string; children: ReactNode; }
export interface DialogTitleProps { id: string; children: ReactNode; }
export interface BadgeProps { variant?: "default" | "secondary" | "warn" | "outline"; children: ReactNode; }
export interface AlertProps { variant?: "warn" | "loss"; title?: string; children: ReactNode; }
export interface TabsProps { items: Array<{ value: string; label: string }>; defaultValue?: string; onChange?: (value: string) => void; }
export interface FlightRow { a: string; b: string; win: "W" | "L" | ""; sets: Array<[number | "UF", number | "UF"]>; tb?: Record<number, number>; status?: "Final" | "In progress" | "Unfinished" | "Retired" | "Default"; }
export interface FlightCardProps { section: "Singles" | "Doubles"; position: number; row: FlightRow; homeAbbr: string; awayAbbr: string; onOpen?: () => void; }
export interface SectionHeadProps { children: ReactNode; }
export interface AbbrProps { large?: boolean; children: ReactNode; }
export interface MatchTotalProps { home: string; away: string; homeAbbr: string; awayAbbr: string; a: number; b: number; meta?: string; action?: string; onAction?: () => void; }
export interface WordmarkProps { mark?: string; }
