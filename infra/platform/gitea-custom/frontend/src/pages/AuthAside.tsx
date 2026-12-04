import { motion } from 'motion/react';
import { ParticleField } from '@/components/ParticleField';
import { BlurText } from '@/components/effects';
import { asset } from '@/lib/utils';

const items = [
  ['Git 仓库托管，HTTPS 与 SSH 访问', 'M3 2.75A2.75 2.75 0 0 1 5.75 0h14.5a.75.75 0 0 1 .75.75v20.5a.75.75 0 0 1-.75.75h-6a.75.75 0 0 1 0-1.5h5.25v-4H6A1.5 1.5 0 0 0 4.5 18v.75c0 .716.43 1.334 1.05 1.605a.75.75 0 0 1-.6 1.374A3.251 3.251 0 0 1 3 18.75ZM19.5 1.5H5.75c-.69 0-1.25.56-1.25 1.25v12.651A2.989 2.989 0 0 1 6 15h13.5Z'],
  ['Pull Request 代码评审', 'M4.75 1.5a3.25 3.25 0 0 1 .745 6.414A3.25 3.25 0 0 1 9 7.914V16.086A3.25 3.25 0 0 1 4.75 22.5a3.25 3.25 0 0 1-.745-6.414A3.25 3.25 0 0 1 .5 10.086V5.914A3.25 3.25 0 0 1 4.75 1.5ZM19.25 7.5a3.25 3.25 0 0 1 .745 6.414 3.25 3.25 0 1 1-1.49 0A3.25 3.25 0 0 1 19.25 7.5Zm-5.72-5.72a.75.75 0 0 1 1.06 0l2.5 2.5a.75.75 0 0 1 0 1.06l-2.5 2.5a.75.75 0 1 1-1.06-1.06L14.69 5.5H12.5a.75.75 0 0 1 0-1.5h2.19l-1.16-1.16a.75.75 0 0 1 0-1.06Z'],
  ['Actions 自动构建与测试', 'M12 1c6.075 0 11 4.925 11 11s-4.925 11-11 11S1 18.075 1 12 5.925 1 12 1ZM2.5 12a9.5 9.5 0 0 0 9.5 9.5 9.5 9.5 0 0 0 9.5-9.5A9.5 9.5 0 0 0 12 2.5 9.5 9.5 0 0 0 2.5 12Zm7.25-4.37L16.5 12l-6.75 4.37Z'],
];

export function AuthAside() {
  const name = (document.querySelector('[data-lj-app="auth-aside"]') as HTMLElement | null)?.dataset.appName ?? '珞珈开源';
  return (
    <div className="relative flex h-full min-h-full flex-col justify-between gap-10 overflow-hidden bg-[radial-gradient(120%_90%_at_20%_0%,#0a3570_0%,#002554_50%,#001431_100%)] p-[clamp(32px,5vw,64px)] text-white max-md:gap-5 max-md:p-7">
      <ParticleField className="opacity-70" />
      <div className="pointer-events-none absolute inset-0 bg-[linear-gradient(rgba(255,255,255,.045)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,.045)_1px,transparent_1px)] bg-[size:56px_56px] [mask-image:radial-gradient(ellipse_80%_70%_at_50%_35%,#000_30%,transparent_80%)]" />
      <img src={asset('pattern-zanjian.svg')} alt="" className="pointer-events-none absolute -bottom-24 -right-24 w-[420px] invert opacity-[.06]" />
      <motion.img initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .7 }} src={asset('lockup-white.svg')} alt="" className="relative w-[min(300px,80%)] max-md:w-[210px]" />
      <div className="relative">
        <h2 className="lj-font-serif mb-2.5 text-[clamp(34px,3.6vw,48px)] font-extrabold tracking-[.08em] max-md:text-[28px]"><BlurText text={name} step={0.08} /></h2>
        <p className="mb-6 text-base text-white/75 max-md:hidden">武汉大学师生的代码托管与协作平台</p>
        <ul className="grid gap-3.5 max-md:hidden">
          {items.map(([t, d], i) => (
            <motion.li key={t} initial={{ opacity: 0, x: -14 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: .4 + i * .12, duration: .6 }} className="flex items-center gap-3 text-[14.5px] text-white/90">
              <span className="grid h-[30px] w-[30px] flex-none place-items-center rounded-[9px] bg-white/[.08] text-[#8be0c3] ring-1 ring-inset ring-white/15"><svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d={d} /></svg></span>{t}
            </motion.li>
          ))}
        </ul>
      </div>
      <motion.img initial={{ opacity: 0 }} animate={{ opacity: .75 }} transition={{ delay: .8, duration: 1 }} src={asset('motto-white.svg')} alt="" className="relative w-[150px] max-md:hidden" />
    </div>
  );
}
