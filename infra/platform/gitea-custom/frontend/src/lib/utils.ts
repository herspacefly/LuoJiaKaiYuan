import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs));

export const reduceMotion = () =>
  typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Gitea injects window.config on every page. */
export interface GiteaConfig {
  appSubUrl: string;
  appUrl: string;
  assetUrlPrefix: string;
}
export const giteaConfig = (): GiteaConfig =>
  (window as unknown as { config?: Partial<GiteaConfig> }).config as GiteaConfig ?? {
    appSubUrl: '',
    appUrl: location.origin + '/',
    assetUrlPrefix: '/assets',
  };

export const asset = (p: string) => `${giteaConfig().assetUrlPrefix}/img/luojia/${p}`;
export const url = (p: string) => `${giteaConfig().appSubUrl}${p}`;

/** WHU brand palette (色彩规范). */
export const whu = {
  navy: '#002554',
  green: '#115740',
  teal: '#00797c',
  lake: '#41b6e6',
  sakura: '#f8a3bc',
  gold: '#ffa300',
  purple: '#33058d',
  red: '#e10800',
  mist: '#c1c6c8',
} as const;
