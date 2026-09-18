import StoryArt from '../artwork/StoryArt';

interface Props {
  title: string;
  lead: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
}

export default function AccountPanel({ title, lead, children, footer }: Props) {
  return (
    <section className="wrap grid min-h-[calc(100svh-180px)] items-center gap-x-[6%] py-10 lg:grid-cols-[minmax(0,460px)_1fr] lg:py-14">
      <div className="mx-auto w-full max-w-[460px]">
        <div className="glass rounded-[20px] p-6 sm:p-9">
          <h1 className="text-[2rem] leading-10 font-[560] tracking-[-0.03em]">{title}</h1>
          <p className="mt-2">{lead}</p>
          <div className="mt-7">{children}</div>
        </div>
        {footer && <p className="mt-6 text-center">{footer}</p>}
      </div>
      <StoryArt kind="mark" className="mx-auto hidden aspect-[660/550] w-full max-w-[600px] lg:block" />
    </section>
  );
}
