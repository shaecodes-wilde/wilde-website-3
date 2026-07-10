import { useEffect, useState } from 'react';

const links = [
  { label: 'Capabilities', href: '#capabilities' },
  { label: 'Method', href: '#method' },
  { label: 'Contact', href: '#contact' }
];

export default function Header() {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    document.body.classList.toggle('menu-open', open);
    return () => document.body.classList.remove('menu-open');
  }, [open]);

  return (
    <header className="site-header">
      <a className="brand" href="#top" aria-label="Wilde Systems home">
        <span className="brand-mark"><img src="/images/ws-fluid.png" alt="" /></span>
        <span>Wilde Systems</span>
      </a>
      <button
        className="menu-trigger"
        type="button"
        aria-expanded={open}
        aria-controls="primary-navigation"
        onClick={() => setOpen((value) => !value)}
      >
        <span>{open ? 'Close' : 'Menu'}</span><i aria-hidden="true" />
      </button>
      <nav className={open ? 'primary-nav is-open' : 'primary-nav'} id="primary-navigation" aria-label="Primary navigation">
        {links.map((link) => (
          <a key={link.href} href={link.href} onClick={() => setOpen(false)}>{link.label}</a>
        ))}
      </nav>
    </header>
  );
}
