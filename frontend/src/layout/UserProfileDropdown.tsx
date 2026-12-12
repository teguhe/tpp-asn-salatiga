import { useEffect, useRef, useState } from 'react';

import { ChevronDown, Info, LogOut, UserRound } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Badge } from '@/components/ui/Badge';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { getInitials } from '@/lib/format';
import { cn } from '@/lib/utils';

interface UserProfileDropdownProps {
  onOpenAbout: () => void;
  className?: string;
}

/**
 * Dropdown profil Google (design.md §5.2).
 * Avatar 30px + nama singkat + chevron; isi: identitas, pembatas,
 * menu aksi, pembatas, lalu tombol Sign Out di PALING BAWAH (danger).
 */
export function UserProfileDropdown({ onOpenAbout, className }: UserProfileDropdownProps) {
  const { t } = useTranslation();
  const { user, signOut } = useAuth();
  const { toast } = useToast();

  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) {
      return;
    }

    const handlePointerDown = (event: MouseEvent) => {
      if (!containerRef.current?.contains(event.target as Node)) {
        setOpen(false);
      }
    };

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpen(false);
      }
    };

    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);

    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [open]);

  if (!user) {
    return null;
  }

  const shortName = user.fullName.split(' ').slice(0, 2).join(' ');
  const initials = getInitials(user.fullName);

  const handleSignOut = () => {
    setOpen(false);
    signOut();
    toast({
      variant: 'info',
      title: t('profile.signOut'),
      description: 'Autentikasi Firebase diaktifkan pada Phase 3.',
    });
  };

  return (
    <div ref={containerRef} className={cn('relative', className)}>
      <button
        type="button"
        onClick={() => setOpen((previous) => !previous)}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={t('topbar.profileMenu')}
        className="flex h-8 items-center gap-1.5 rounded-sm px-1 transition-colors duration-[120ms] hover:bg-surface-alt"
      >
        {user.photoUrl ? (
          <img
            src={user.photoUrl}
            alt=""
            className="h-[30px] w-[30px] rounded-full border border-rule object-cover"
            referrerPolicy="no-referrer"
          />
        ) : (
          <span
            className="flex h-[30px] w-[30px] items-center justify-center rounded-full border border-rule bg-accent-subtle text-[11px] font-semibold text-accent"
            aria-hidden="true"
          >
            {initials}
          </span>
        )}

        <span className="hidden max-w-[120px] truncate text-[12px] font-medium text-content-primary md:block">
          {shortName}
        </span>

        <ChevronDown
          className={cn(
            'h-3.5 w-3.5 text-content-muted transition-transform duration-[120ms]',
            open && 'rotate-180',
          )}
          aria-hidden="true"
        />
      </button>

      {open ? (
        <div
          role="menu"
          aria-label={t('topbar.profileMenu')}
          className="dropdown-menu absolute right-0 top-full z-dropdown mt-1 w-[240px] overflow-hidden rounded-md border border-rule bg-surface shadow-dropdown"
        >
          {/* Header identitas */}
          <div className="flex items-center gap-2 border-b border-rule px-2.5 py-2.5">
            {user.photoUrl ? (
              <img
                src={user.photoUrl}
                alt=""
                className="h-9 w-9 shrink-0 rounded-full border border-rule object-cover"
                referrerPolicy="no-referrer"
              />
            ) : (
              <span
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-rule bg-accent-subtle text-[12px] font-semibold text-accent"
                aria-hidden="true"
              >
                {initials}
              </span>
            )}

            <div className="min-w-0">
              <p className="truncate text-[12.5px] font-semibold text-content-primary">
                {user.fullName}
              </p>
              <p className="truncate text-[11px] text-content-muted">{user.email}</p>
              <div className="mt-1">
                <Badge variant="accent">{t(`role.${user.role}`)}</Badge>
              </div>
            </div>
          </div>

          {/* Menu aksi */}
          <div className="py-1">
            <button
              type="button"
              role="menuitem"
              className="flex w-full items-center gap-2 px-2.5 py-1.5 text-left text-[12px] text-content-secondary transition-colors duration-[120ms] hover:bg-surface-alt hover:text-content-primary"
              onClick={() => setOpen(false)}
            >
              <UserRound className="h-3.5 w-3.5" aria-hidden="true" />
              {t('profile.account')}
            </button>

            <button
              type="button"
              role="menuitem"
              className="flex w-full items-center gap-2 px-2.5 py-1.5 text-left text-[12px] text-content-secondary transition-colors duration-[120ms] hover:bg-surface-alt hover:text-content-primary"
              onClick={() => {
                setOpen(false);
                onOpenAbout();
              }}
            >
              <Info className="h-3.5 w-3.5" aria-hidden="true" />
              {t('profile.about')}
            </button>
          </div>

          {/* Footer wajib: Sign Out paling bawah */}
          <div className="border-t border-rule">
            <button
              type="button"
              role="menuitem"
              onClick={handleSignOut}
              className="flex w-full items-center gap-2 px-2.5 py-2 text-left text-[12px] font-medium transition-colors duration-[120ms] hover:bg-danger-bg"
              style={{ color: 'var(--color-danger-solid)' }}
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              {t('profile.signOut')}
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
