import { useEffect, useState, type ReactNode } from 'react';
import { motion, useScroll, useTransform } from 'motion/react';
import { ParticleField } from '@/components/ParticleField';
import { BlurText, CountUp, GradientBorderButton, Magnet, Marquee, Meteors, Reveal, SpotlightCard, Terminal } from '@/components/effects';
import { fetchLandingData, relTime, type Repo } from '@/lib/api';
import { asset, giteaConfig, url } from '@/lib/utils';

/* ---- icons (octicon paths, 24px) ---- */
const I = {
  repo: 'M3 2.75A2.75 2.75 0 0 1 5.75 0h14.5a.75.75 0 0 1 .75.75v20.5a.75.75 0 0 1-.75.75h-6a.75.75 0 0 1 0-1.5h5.25v-4H6A1.5 1.5 0 0 0 4.5 18v.75c0 .716.43 1.334 1.05 1.605a.75.75 0 0 1-.6 1.374A3.251 3.251 0 0 1 3 18.75ZM19.5 1.5H5.75c-.69 0-1.25.56-1.25 1.25v12.651A2.989 2.989 0 0 1 6 15h13.5Z M7 18.25a.25.25 0 0 1 .25-.25h5a.25.25 0 0 1 .25.25v5.01a.25.25 0 0 1-.397.201l-2.206-1.604a.25.25 0 0 0-.294 0L7.397 23.46a.25.25 0 0 1-.397-.2v-5.01Z',
  pr: 'M4.75 1.5a3.25 3.25 0 0 1 .745 6.414A3.25 3.25 0 0 1 9 7.914V16.086A3.25 3.25 0 0 1 4.75 22.5a3.25 3.25 0 0 1-.745-6.414A3.25 3.25 0 0 1 .5 10.086V5.914A3.25 3.25 0 0 1 4.75 1.5ZM19.25 7.5a3.25 3.25 0 0 1 .745 6.414 3.25 3.25 0 1 1-1.49 0A3.25 3.25 0 0 1 19.25 7.5Zm-5.72-5.72a.75.75 0 0 1 1.06 0l2.5 2.5a.75.75 0 0 1 0 1.06l-2.5 2.5a.75.75 0 1 1-1.06-1.06L14.69 5.5H12.5a.75.75 0 0 1 0-1.5h2.19l-1.16-1.16a.75.75 0 0 1 0-1.06Z',
  issue: 'M12 1c6.075 0 11 4.925 11 11s-4.925 11-11 11S1 18.075 1 12 5.925 1 12 1ZM2.5 12a9.5 9.5 0 0 0 9.5 9.5 9.5 9.5 0 0 0 9.5-9.5A9.5 9.5 0 0 0 12 2.5 9.5 9.5 0 0 0 2.5 12Zm9.5 2a2 2 0 1 1-.001-3.999A2 2 0 0 1 12 14Z',
  play: 'M12 1c6.075 0 11 4.925 11 11s-4.925 11-11 11S1 18.075 1 12 5.925 1 12 1ZM2.5 12a9.5 9.5 0 0 0 9.5 9.5 9.5 9.5 0 0 0 9.5-9.5A9.5 9.5 0 0 0 12 2.5 9.5 9.5 0 0 0 2.5 12Zm7.25-4.37L16.5 12l-6.75 4.37Z',
  pkg: 'm12.876.64 10 5.5a.75.75 0 0 1 0 1.32l-10 5.5a.75.75 0 0 1-.752 0l-10-5.5a.75.75 0 0 1 0-1.32l10-5.5a.75.75 0 0 1 .752 0ZM12 12.5v10.7l10-5.5v-9.2L12 12.5Zm-1.5 0L.5 8.5v9.2l10 5.5V12.5Z',
  org: 'M12 1.5a3.5 3.5 0 1 1 0 7 3.5 3.5 0 0 1 0-7ZM5 12a3 3 0 1 1 0 6 3 3 0 0 1 0-6Zm14 0a3 3 0 1 1 0 6 3 3 0 0 1 0-6ZM12 13c2.5 0 4.5 1.3 5.3 3.2.3.7-.2 1.3-.9 1.3H7.6c-.7 0-1.2-.6-.9-1.3C7.5 14.3 9.5 13 12 13Z',
  book: 'M0 3.75A.75.75 0 0 1 .75 3h7.497c1.566 0 2.945.8 3.751 2.014A4.495 4.495 0 0 1 15.75 3h7.5a.75.75 0 0 1 .75.75v15.063a.752.752 0 0 1-.755.75l-7.682-.052a3 3 0 0 0-2.142.878l-.89.891a.75.75 0 0 1-1.061 0l-.902-.901a2.996 2.996 0 0 0-2.121-.879H.75a.75.75 0 0 1-.75-.75Zm12.75 15.232a4.503 4.503 0 0 1 2.823-.971l6.927.047V4.5h-6.75a3 3 0 0 0-3 3ZM11.247 7.497a3 3 0 0 0-3-2.997H1.5V18h6.947c1.018 0 2.006.346 2.803.98Z',
  search: 'M10.68 11.74a6 6 0 0 1-7.922-8.982 6 6 0 0 1 8.982 7.922l3.04 3.04a.749.749 0 0 1-.326 1.275.749.749 0 0 1-.734-.215ZM11.5 7a4.499 4.499 0 1 0-8.997 0A4.499 4.499 0 1 0 11.5 7Z',
  arrow: 'M8.22 2.97a.75.75 0 0 1 1.06 0l4.25 4.25a.75.75 0 0 1 0 1.06l-4.25 4.25a.751.751 0 0 1-1.042-.018.751.751 0 0 1-.018-1.042L11.44 8H2.75a.75.75 0 0 1 0-1.5h8.69L8.22 4.03a.75.75 0 0 1 0-1.06Z',
};
const Icon = ({ d, size = 22, className = '' }: { d: string; size?: number; className?: string }) => (
  <svg width={size} height={size} viewBox={size <= 16 ? '0 0 16 16' : '0 0 24 24'} fill="currentColor" className={className} aria-hidden="true"><path d={d} /></svg>
);

const features: Array<{ icon: string; title: string; text: string; wide?: boolean; tint: string; extra?: ReactNode }> = [
  { icon: I.repo, title: '代码托管', wide: true, tint: 'from-mint to-green', text: 'HTTPS 与 SSH 访问 Git 仓库，分支、标签、Release、Wiki 一应俱全，在线浏览和编辑文件，代码高亮与 Markdown 渲染。',
    extra: <div className="mt-5 rounded-xl bg-navy px-4 py-3 font-mono text-[13px] leading-7 text-[#dce4f0] ring-1 ring-white/[.06]"><span className="text-white/50">$</span> git push origin <span className="text-[#8be0c3]">main</span><br /><span className="text-white/50">→ 提交已同步，团队成员即时可见</span></div> },
  { icon: I.pr, title: 'Pull Request 评审', tint: 'from-[#6fcdf0] to-[#1e8fc4]', text: '逐行评论、建议修改、审批合并，适合助教批改与组内互审。',
    extra: <div className="mt-5 space-y-2"><div className="flex gap-2.5 rounded-xl bg-white/[.05] p-3 text-[13px] leading-relaxed text-white/80 ring-1 ring-white/10"><span className="grid h-6 w-6 flex-none place-items-center rounded-full bg-teal text-xs text-white">助</span>第 42 行可以提前返回，减少一层嵌套。</div><div className="text-[13px] font-semibold text-[#3ddc97]">✓ 已批准，可以合并</div></div> },
  { icon: I.issue, title: 'Issue 与项目看板', tint: 'from-sakura to-[#e2648c]', text: '标签、里程碑和看板统一管理任务进度，课程迭代一目了然。' },
  { icon: I.play, title: 'Actions 自动化', tint: 'from-[#ffc24d] to-[#f08c00]', text: '兼容 GitHub Actions 语法，推送即触发构建与测试。' },
  { icon: I.pkg, title: '软件包仓库', tint: 'from-[#7a4fd6] to-plum', text: 'npm、PyPI、Maven、容器镜像等格式，课题组共享依赖。' },
  { icon: I.org, title: '组织与团队权限', wide: true, tint: 'from-[#1aa8aa] to-teal', text: '按学院、课程、课题组或社团建立组织，团队按读、写、管理分级授权，成员变动随时调整。',
    extra: <div className="mt-5 flex flex-wrap gap-2">{['计算机学院', '数据结构课程组', '遥感实验室', '开源社团'].map((t) => <span key={t} className="rounded-full bg-white/[.06] px-3 py-1 text-[13px] text-white/75 ring-1 ring-white/10">{t}</span>)}</div> },
  { icon: I.book, title: 'Wiki 与文档', tint: 'from-[#6fcdf0] to-[#1e8fc4]', text: '每个仓库自带 Wiki，实验指导、接口文档和组会记录与代码放在一起。' },
];

const steps = [
  ['注册账号', '使用用户名和邮箱注册，建议填写学校邮箱，方便同学和老师找到你。'],
  ['创建仓库或加入组织', '新建个人仓库，或请课程、课题组的管理员把你加入组织团队。'],
  ['推送第一行代码', '复制仓库地址，用 Git 推送代码，再发起一个 Pull Request 请同伴评审。'],
];

function RepoCard({ r }: { r: Repo }) {
  return (
    <a href={r.html_url} className="flex w-[300px] flex-col gap-2.5 rounded-2xl bg-white/[.04] p-5 ring-1 ring-white/10 transition hover:-translate-y-0.5 hover:bg-white/[.07] hover:ring-lake/50">
      <div className="flex items-center gap-2.5">
        <img src={r.owner?.avatar_url} alt="" loading="lazy" className="h-6 w-6 rounded-md" />
        <span className="truncate font-semibold text-[#8be0c3]">{r.full_name}</span>
      </div>
      <p className="line-clamp-2 min-h-[2.6em] text-[13.5px] leading-relaxed text-white/60">{r.description || '暂无简介'}</p>
      <div className="flex gap-3 text-xs text-white/45">{r.language && <span>{r.language}</span>}<span>★ {r.stars_count}</span><span>{relTime(r.updated_at)} 更新</span></div>
    </a>
  );
}

export function Landing() {
  const [data, setData] = useState<{ repos: Repo[]; ranking: Repo[]; total: number; users: number; orgs: number; downloads: Record<string, number> } | null>(null);
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading');
  const { scrollY } = useScroll();
  const heroY = useTransform(scrollY, [0, 600], [0, 120]);
  const heroOpacity = useTransform(scrollY, [0, 500], [1, 0.35]);
  const showRegister = (document.querySelector('[data-lj-app="landing"]') as HTMLElement | null)?.dataset.register !== 'false';
  const appUrl = giteaConfig().appUrl.replace(/\/$/, '');

  useEffect(() => {
    fetchLandingData()
      .then((payload) => { setData(payload); setStatus('ready'); })
      .catch(() => { setData(null); setStatus('error'); });
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null;
      if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey || (t && (t.isContentEditable || /^(input|textarea|select)$/i.test(t.tagName)))) return;
      e.preventDefault();
      document.getElementById('lj-q')?.focus();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);

  const showStats = data && data.total >= 3;

  return (
    <div className="bg-ink text-white">
      {/* ================= HERO ================= */}
      <section className="relative isolate overflow-hidden bg-[radial-gradient(120%_90%_at_50%_0%,#0a3570_0%,#002554_45%,#001431_100%)]">
        <ParticleField />
        <Meteors count={10} />
        <div className="pointer-events-none absolute inset-0 bg-[linear-gradient(rgba(255,255,255,.045)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,.045)_1px,transparent_1px)] bg-[size:56px_56px] [mask-image:radial-gradient(ellipse_80%_70%_at_50%_35%,#000_30%,transparent_80%)]" />
        <img src={asset('pattern-xiangyun.svg')} alt="" className="pointer-events-none absolute left-[3%] top-[14%] w-28 invert opacity-[.07] max-md:hidden" />
        <img src={asset('pattern-xiangyun.svg')} alt="" className="pointer-events-none absolute right-[3%] top-[36%] w-28 -scale-x-100 invert opacity-[.07] max-md:hidden" />

        <motion.div style={{ y: heroY, opacity: heroOpacity }} className="relative z-10 mx-auto grid max-w-[1200px] items-center gap-14 px-6 pb-32 pt-[clamp(72px,10vw,128px)] lg:grid-cols-[1.08fr_.92fr]">
          <div className="min-w-0">
            <motion.a initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .6 }} href={url('/explore/repos')}
              className="inline-flex items-center gap-2.5 rounded-full bg-white/[.1] py-1.5 pl-2.5 pr-3.5 text-[13.5px] font-medium text-white ring-1 ring-inset ring-white/25 backdrop-blur transition hover:bg-white/[.12]">
              <span className="h-2 w-2 rounded-full bg-[#3ddc97] shadow-[0_0_0_4px_rgba(61,220,151,.2)]" />武汉大学师生的代码协作平台<Icon d={I.arrow} size={14} />
            </motion.a>
            <h1 className="mb-5 mt-6 text-[clamp(48px,6.6vw,88px)] font-extrabold leading-[1.05] tracking-[.04em]">
              <BlurText text="珞珈开源" className="lj-font-serif lj-shimmer" step={0.09} />
            </h1>
            <motion.p initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: .5, duration: .7 }} className="mb-8 max-w-[34em] text-[clamp(15px,1.4vw,18px)] leading-[1.8] text-white/75 [text-wrap:pretty]">
              托管代码、评审合并、跟踪问题、自动构建与发布软件包。<br className="max-md:hidden" />课程作业、科研项目和社团开源，都能在珞珈山下协同完成。
            </motion.p>
            <motion.form initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: .65, duration: .7 }} action={url('/explore/repos')} method="get" role="search"
              className="flex h-14 max-w-[560px] items-center gap-2.5 rounded-2xl bg-white/[.97] pl-4 pr-1.5 text-[#5f6b80] shadow-[0_20px_50px_-20px_rgba(0,0,0,.6),0_0_0_1px_rgba(255,255,255,.3)] transition focus-within:shadow-[0_20px_50px_-20px_rgba(0,0,0,.6),0_0_0_4px_rgba(65,182,230,.45)]">
              <Icon d={I.search} size={18} />
              <input id="lj-q" type="search" name="q" placeholder="搜索仓库、课程项目、实验代码…" aria-label="搜索仓库" autoComplete="off" className="h-full min-w-0 flex-1 bg-transparent text-[15px] text-[#14213a] outline-none placeholder:text-[#8b95a7]" />
              <kbd className="rounded-md border border-[#d5dbe3] px-1.5 font-mono text-xs leading-[18px] text-[#7b8597] max-sm:hidden">/</kbd>
              <button type="submit" className="h-[42px] rounded-xl bg-navy px-4 font-semibold text-white transition hover:bg-green">搜索</button>
            </motion.form>
            <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: .8, duration: .7 }} className="mt-7 flex flex-wrap items-center gap-3">
              {showRegister && <Magnet><GradientBorderButton href={url('/user/sign_up')} primary>免费注册 <Icon d={I.arrow} size={16} /></GradientBorderButton></Magnet>}
              <Magnet><GradientBorderButton href={url('/user/login')}>登录</GradientBorderButton></Magnet>
              <a href={url('/explore/repos')} className="inline-flex items-center gap-1 px-2 text-[15px] font-semibold text-white/85 transition hover:text-white max-sm:w-full max-sm:px-0">浏览公开项目 <Icon d={I.arrow} size={14} /></a>
            </motion.div>
          </div>
          <motion.div initial={{ opacity: 0, x: 40, rotateY: -12 }} animate={{ opacity: 1, x: 0, rotateY: -6 }} transition={{ delay: .3, duration: 1, ease: [0.2, 0.8, 0.2, 1] }} whileHover={{ rotateY: 0, rotateX: 0 }} style={{ transformPerspective: 1400, rotateX: 2 }} className="min-w-0 max-lg:max-w-[640px]">
            <Terminal lines={[
              ['cmd', `git clone ${appUrl.replace(/^https?:\/\//, '')}/whu-cs/os-lab.git`],
              ['out', "正克隆到 'os-lab'... 完成。"],
              ['cmd', 'git switch -c feat/scheduler'],
              ['cmd', 'git commit -am "实现多级反馈队列调度"'],
              ['cmd', 'git push -u origin feat/scheduler'],
              ['ok', '✓ 已推送，前往网页创建 Pull Request'],
            ]} />
          </motion.div>
        </motion.div>

        {showStats && (
          <Reveal className="relative z-10 mx-auto flex max-w-[1200px] justify-center gap-[clamp(24px,8vw,120px)] px-6 pb-24">
            {[['公开仓库', data.total], ['注册师生', data.users], ['学院与团队', data.orgs]].map(([label, n]) => (
              <div key={label as string} className="flex flex-col items-center gap-1">
                <CountUp to={n as number} className="text-[clamp(28px,3.4vw,40px)] font-bold" /><span className="text-[13.5px] tracking-[.1em] text-white/80">{label}</span>
              </div>
            ))}
          </Reveal>
        )}
        <img src={asset('pattern-xieshan.svg')} alt="" className="pointer-events-none absolute bottom-3 left-1/2 w-[min(720px,86%)] -translate-x-1/2 invert opacity-[.14]" />
      </section>

      {/* ================= FEATURES ================= */}
      <section className="mx-auto max-w-[1200px] px-6 pt-[clamp(72px,8vw,112px)]">
        <Reveal className="mx-auto mb-12 max-w-[720px] text-center">
          <span className="inline-block rounded-full bg-mint/10 px-3 py-1 text-xs font-semibold tracking-[.14em] text-[#8be0c3] ring-1 ring-inset ring-mint/30">一站式协作</span>
          <h2 className="mb-3 mt-4 text-[clamp(28px,3.4vw,42px)] font-bold leading-tight tracking-[.02em]"><BlurText text="从第一次提交，到正式发布" step={0.03} /></h2>
          <p className="text-base leading-relaxed text-white/60 [text-wrap:pretty]">与 GitHub 一致的工作方式，学习成本低；数据存放在校内自托管服务器上。</p>
        </Reveal>
        <div className="grid gap-[18px] md:grid-cols-2 lg:grid-cols-3">
          {features.map((f, i) => (
            <Reveal key={f.title} delay={Math.min(i, 6) * 0.06} className={f.wide ? 'lg:col-span-2' : ''}>
              <SpotlightCard className="h-full p-7">
                <div className={`inline-grid h-12 w-12 place-items-center rounded-[13px] bg-gradient-to-br text-white shadow-[0_10px_20px_-10px_rgba(0,0,0,.6)] ${f.tint}`}><Icon d={f.icon} /></div>
                <h3 className="mb-2 mt-4 text-lg font-bold">{f.title}</h3>
                <p className="text-[14.5px] leading-[1.75] text-white/65 [text-wrap:pretty]">{f.text}</p>
                {f.extra}
              </SpotlightCard>
            </Reveal>
          ))}
        </div>
      </section>

      {status === 'loading' && (
        <section className="mx-auto max-w-[1200px] px-6 pt-[clamp(72px,8vw,112px)]" aria-busy="true">
          <div className="h-[180px] animate-pulse rounded-2xl bg-white/[.04] ring-1 ring-white/10" />
          <p className="mt-4 text-center text-sm text-white/50">正在加载近期推荐项目…</p>
        </section>
      )}
      {status === 'error' && (
        <section className="mx-auto max-w-[1200px] px-6 pt-[clamp(72px,8vw,112px)]">
          <p className="text-center text-sm text-white/60">推荐项目暂时无法加载，请稍后刷新页面。</p>
        </section>
      )}
      {status === 'ready' && data && data.repos.length < 3 && (
        <section className="mx-auto max-w-[1200px] px-6 pt-[clamp(72px,8vw,112px)]">
          <p className="text-center text-sm text-white/60">公开项目还在陆续发布中，登录后可以发布第一个仓库。</p>
        </section>
      )}

      {/* ================= RECENT REPOS ================= */}
      {data && data.repos.length >= 3 && (
        <section className="mx-auto max-w-[1200px] px-6 pt-[clamp(72px,8vw,112px)]">
          <Reveal className="mx-auto mb-10 max-w-[720px] text-center">
            <span className="inline-block rounded-full bg-lake/10 px-3 py-1 text-xs font-semibold tracking-[.14em] text-lake ring-1 ring-inset ring-lake/30">正在发生</span>
            <h2 className="mt-4 text-[clamp(28px,3.4vw,42px)] font-bold leading-tight">近期推荐项目</h2>
          </Reveal>
          <Marquee speed={data.repos.length * 6}>{data.repos.map((r) => <RepoCard key={r.id} r={r} />)}</Marquee>
          <div className="mt-8 text-center"><GradientBorderButton href={url('/explore/repos')}>查看全部项目 <Icon d={I.arrow} size={16} /></GradientBorderButton></div>
        </section>
      )}


      {/* ================= RANKING ================= */}
      {data && data.ranking.length >= 3 && (
        <section className="mx-auto max-w-[1200px] px-6 pt-[clamp(72px,8vw,112px)]">
          <Reveal className="mx-auto mb-10 max-w-[720px] text-center">
            <span className="inline-block rounded-full bg-sakura/10 px-3 py-1 text-xs font-semibold tracking-[.14em] text-sakura ring-1 ring-inset ring-sakura/30">热门排行</span>
            <h2 className="mt-4 text-[clamp(28px,3.4vw,42px)] font-bold leading-tight">收藏与下载</h2>
            <p className="mt-3 text-base leading-relaxed text-white/60">按 Star 收藏排序；下载量统计已发布发行版的附件下载次数。</p>
          </Reveal>
          <div className="grid gap-[18px] lg:grid-cols-2">
            <Reveal>
              <SpotlightCard className="h-full p-7">
                <h3 className="mb-4 text-lg font-bold">收藏量排行</h3>
                <ol className="space-y-3">
                  {data.ranking.map((repo, index) => (
                    <li key={repo.id} className="flex min-w-0 items-center gap-3 rounded-xl bg-white/[.04] px-4 py-3 ring-1 ring-white/10">
                      <span className="w-6 flex-none font-mono text-sm text-gold">{index + 1}</span>
                      <a href={repo.html_url} className="min-w-0 flex-1 truncate font-semibold text-[#8be0c3] hover:text-white">{repo.full_name}</a>
                      <span className="flex-none text-xs text-white/55">★ {repo.stars_count}</span>
                    </li>
                  ))}
                </ol>
              </SpotlightCard>
            </Reveal>
            <Reveal delay={0.08}>
              <SpotlightCard className="h-full p-7">
                <h3 className="mb-4 text-lg font-bold">发行版下载</h3>
                <ol className="space-y-3">
                  {data.ranking.map((repo, index) => (
                    <li key={repo.id} className="flex min-w-0 items-center gap-3 rounded-xl bg-white/[.04] px-4 py-3 ring-1 ring-white/10">
                      <span className="w-6 flex-none font-mono text-sm text-sakura">{index + 1}</span>
                      <span className="min-w-0 flex-1 truncate text-[13.5px] text-white/75">{repo.full_name}</span>
                      <span className="flex-none text-xs text-white/55">{data.downloads[repo.full_name] ?? '—'} 次</span>
                    </li>
                  ))}
                </ol>
                <p className="mt-4 text-xs leading-relaxed text-white/40">仅统计仓库 Releases 中附件的下载；未发布发行版的仓库显示 0。</p>
              </SpotlightCard>
            </Reveal>
          </div>
        </section>
      )}

      {/* ================= STEPS ================= */}
      <section className="mx-auto max-w-[1200px] px-6 pt-[clamp(72px,8vw,112px)]">
        <Reveal className="mx-auto mb-10 max-w-[720px] text-center">
          <span className="inline-block rounded-full bg-gold/10 px-3 py-1 text-xs font-semibold tracking-[.14em] text-gold ring-1 ring-inset ring-gold/30">三步上手</span>
          <h2 className="mt-4 text-[clamp(28px,3.4vw,42px)] font-bold leading-tight">几分钟就能开始协作</h2>
        </Reveal>
        <ol className="grid gap-[18px] md:grid-cols-3">
          {steps.map(([t, d], i) => (
            <Reveal key={t} delay={i * 0.1}>
              <SpotlightCard className="h-full p-7" tilt={4}>
                <b className="block bg-gradient-to-br from-[#8be0c3] to-lake bg-clip-text font-mono text-[40px] leading-none text-transparent">0{i + 1}</b>
                <h3 className="mb-2 mt-4 text-[17px] font-bold">{t}</h3>
                <p className="leading-[1.75] text-white/65 [text-wrap:pretty]">{d}</p>
              </SpotlightCard>
            </Reveal>
          ))}
        </ol>
      </section>

      {/* ================= MOTTO ================= */}
      <section className="relative mt-[clamp(80px,9vw,120px)] overflow-hidden bg-gradient-to-r from-[#0d4836] via-green to-navy-2">
        <div className="pointer-events-none absolute inset-0 opacity-[.08] invert" style={{ background: `url(${asset('pattern-yunlei.svg')}) 0 0 / 120px 120px repeat` }} />
        <img src={asset('pattern-xieshan.svg')} alt="" className="pointer-events-none absolute left-1/2 top-4 w-[min(820px,90%)] -translate-x-1/2 invert opacity-[.14]" />
        <Reveal className="relative mx-auto flex max-w-[1100px] flex-col items-center justify-between gap-10 px-6 pb-16 pt-[72px] md:flex-row">
          <motion.img whileHover={{ scale: 1.03 }} src={asset('motto-white.svg')} alt="自强 弘毅 求是 拓新" className="h-[clamp(96px,13vw,150px)] w-auto drop-shadow-[0_8px_24px_rgba(0,0,0,.25)]" />
          <div className="max-w-[420px] text-center md:text-left">
            <p className="mb-6 text-[17px] leading-[1.8] text-white/90 [text-wrap:pretty]">以校训为底色，为武大师生提供一个可靠的代码协作空间。</p>
            <Magnet>
              <a href={url(showRegister ? '/user/sign_up' : '/user/login')} className="inline-flex h-12 items-center gap-2 rounded-full bg-white px-6 font-semibold text-navy shadow-[0_12px_30px_-12px_rgba(0,0,0,.5)] transition hover:-translate-y-0.5">
                {showRegister ? '加入珞珈开源' : '登录珞珈开源'} <Icon d={I.arrow} size={16} />
              </a>
            </Magnet>
          </div>
        </Reveal>
      </section>
    </div>
  );
}
