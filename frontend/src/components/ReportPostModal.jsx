
import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import {
  X,
  CheckCircle2,
} from 'lucide-react';

import { submitPostReport } from '../api/publicApi';

const REPORT_REASONS = [
  { value: 'spam', label: 'Spam or misleading content' },
  { value: 'harassment', label: 'Harassment or hate speech' },
  { value: 'copyright', label: 'Copyright or plagiarism violation' },
  { value: 'other', label: 'Other' },
];

export default function ReportPostModal({
  isOpen,
  onClose,
  slug,
  postSlug,
  postTitle,
}) {
  const [reason, setReason] = useState('spam');
  const [details, setDetails] = useState('');

  const mutation = useMutation({
    mutationFn: (payload) =>
      submitPostReport(slug, postSlug, payload),
  });

  if (!isOpen) return null;

  const handleSubmit = (e) => {
    e.preventDefault();

    mutation.mutate({
      reason,
      details: details.trim(),
    });
  };

  const handleClose = () => {
    setReason('spam');
    setDetails('');
    mutation.reset();
    onClose();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-[2px]"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget && !mutation.isPending) {
          handleClose();
        }
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="report-modal-title"
        className="w-full max-w-md rounded-[2px] border border-[#E5E2DC] bg-[#FAF9F6] p-6 text-[#1A1A1A] shadow-[0_8px_24px_rgba(26,26,26,0.12)]"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2
              id="report-modal-title"
              className="font-serif text-2xl text-[#1A1A1A]"
            >
              Report Article
            </h2>
          </div>

          <button
            type="button"
            onClick={handleClose}
            disabled={mutation.isPending}
            aria-label="Close report dialog"
            className="rounded-[2px] p-1 text-[#6B6860] transition hover:bg-[#F0EEE8] hover:text-[#1A1A1A] disabled:opacity-50"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {postTitle && (
          <p className="mt-4 border-b border-[#E5E2DC] pb-4 text-sm text-[#6B6860]">
            Dispatch: “{postTitle}”
          </p>
        )}

        {mutation.isSuccess ? (
          <div className="space-y-3 py-6 text-center">
            <CheckCircle2 className="mx-auto h-10 w-10 text-[#B91C1C]" />

            <h3 className="font-serif text-xl text-[#1A1A1A]">
              Report Submitted
            </h3>

            <p className="text-sm leading-relaxed text-[#6B6860]">
              Thank you. The publication editors have been notified
              to review this post.
            </p>

            <button
              type="button"
              onClick={handleClose}
              className="mt-2 rounded-[2px] bg-[#B91C1C] px-5 py-2 text-sm font-medium text-white transition hover:bg-[#991B1B]"
            >
              Close
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-4 space-y-4">
            <div>
              <label
                htmlFor="report-reason"
                className="mb-1 block text-xs font-medium uppercase tracking-wider text-[#1A1A1A]"
              >
                Reason
              </label>

              <select
                id="report-reason"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                className="w-full rounded-[2px] border border-[#D6D2C8] bg-white px-3 py-2 text-sm text-[#1A1A1A] focus:border-[#1A1A1A] focus:outline-none"
              >
                {REPORT_REASONS.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="report-details"
                className="mb-1 block text-xs font-medium uppercase tracking-wider text-[#1A1A1A]"
              >
                Additional Details (optional)
              </label>

              <textarea
                id="report-details"
                rows={3}
                maxLength={1000}
                value={details}
                onChange={(e) => setDetails(e.target.value)}
                placeholder="Provide context to help moderators review this post..."
                className="w-full resize-y rounded-[2px] border border-[#D6D2C8] bg-white px-3 py-2 text-sm text-[#1A1A1A] placeholder:text-[#8A867E] focus:border-[#1A1A1A] focus:outline-none"
              />

              <p className="mt-1 text-right text-xs text-[#8A867E]">
                {details.length}/1000
              </p>
            </div>

            {mutation.isError && (
              <p
                role="alert"
                className="rounded-[2px] border border-[#E5E2DC] bg-[#F5EFEC] px-3 py-2 text-xs text-[#B91C1C]"
              >
                {mutation.error?.response?.data?.detail ||
                  'Could not submit report. Please try again.'}
              </p>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={handleClose}
                disabled={mutation.isPending}
                className="rounded-[2px] border border-[#D6D2C8] bg-transparent px-4 py-2 text-sm font-medium text-[#1A1A1A] transition hover:bg-[#F0EEE8] disabled:opacity-50"
              >
                Cancel
              </button>

              <button
                type="submit"
                disabled={mutation.isPending || !slug || !postSlug}
                className="rounded-[2px] bg-[#B91C1C] px-4 py-2 text-sm font-medium text-white transition hover:bg-[#991B1B] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {mutation.isPending
                  ? 'Submitting...'
                  : 'Submit Report'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
