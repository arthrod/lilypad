import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/src/components/ui/alert-dialog';
import { useState } from 'react';
import { Button, type ButtonProps } from './ui/button';

interface DeleteButtonProps extends Omit<ButtonProps, 'onClick'> {
  onDelete: () => void | Promise<void>;
  title: string;
  confirmationText?: string;
}

export function DeleteButton({
  onDelete,
  title,
  confirmationText,
  children = 'Delete',
  ...buttonProps
}: DeleteButtonProps) {
  const [open, setOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [inputValue, setInputValue] = useState('');
  const [error, setError] = useState<string | null>(null);

  const handleDelete = async () => {
    setIsDeleting(true);
    setError(null);
    try {
      await onDelete();
      setOpen(false);
      setInputValue('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete');
    } finally {
      setIsDeleting(false);
    }
  };

  const handleOpenChange = (newOpen: boolean) => {
    setOpen(newOpen);
    if (!newOpen) {
      setInputValue('');
      setError(null);
    }
  };

  const isConfirmationValid = confirmationText
    ? inputValue === confirmationText
    : true;

  return (
    <>
      <Button
        variant="destructive"
        {...buttonProps}
        onClick={() => setOpen(true)}
      >
        {children}
      </Button>
      <AlertDialog open={open} onOpenChange={handleOpenChange}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{title}</AlertDialogTitle>
            <AlertDialogDescription>
              Are you sure? This action cannot be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          {confirmationText && (
            <div className="py-4">
              <p className="text-sm text-muted-foreground mb-2">
                Type <strong>{confirmationText}</strong> to confirm:
              </p>
              <input
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                className="w-full px-3 py-2 border border-input rounded-md bg-background text-sm"
                placeholder={confirmationText}
                disabled={isDeleting}
                autoComplete="off"
              />
            </div>
          )}
          {error && (
            <div className="text-sm text-destructive bg-destructive/10 p-3 rounded-md">
              {error}
            </div>
          )}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={isDeleting}>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => void handleDelete()}
              disabled={isDeleting || !isConfirmationValid}
              className="bg-destructive text-primary-foreground hover:bg-destructive/90"
            >
              {isDeleting ? 'Deleting...' : 'Delete'}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
