import { useState } from "react";
import { Link, useNavigate } from "react-router";

import {
  Eye,
  EyeOff,
  LoaderCircle,
  AlertCircle,
  CheckCircle2,
} from "lucide-react";

import { useAuth } from "../../context/AuthContextValue";

export function Register() {
  const { register, isLoading: authLoading } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
    confirmPassword: "",
  });

  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [validationErrors, setValidationErrors] = useState({});

  const isSubmitting = loading || authLoading;

  const passwordMeetsRequirement = form.password.length >= 8;

  const handleChange = (event) => {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));

    setValidationErrors((previous) => ({
      ...previous,
      [name]: "",
    }));

    setError("");
  };
  
  const validateForm = () => {
    const errors = {};

    const full_name = form.full_name.trim();
    const email = form.email.trim();

    if (!full_name) {
      errors.full_name = "Full name is required.";
    } else if (full_name.length < 2) {
      errors.full_name =
        "Name must contain at least 2 characters.";
    }

    if (!email) {
      errors.email = "Email address is required.";
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      errors.email = "Enter a valid email address.";
    }

    if (!form.password) {
      errors.password = "Password is required.";
    } else if (form.password.length < 8) {
      errors.password =
        "Password must contain at least 8 characters.";
    }

    if (!form.confirmPassword) {
      errors.confirmPassword =
        "Please confirm your password.";
    } else if (form.password !== form.confirmPassword) {
      errors.confirmPassword = "Passwords do not match.";
    }

    setValidationErrors(errors);

    return Object.keys(errors).length === 0;
  };

  const getErrorMessage = (err) => {
    const data = err?.response?.data;

    if (typeof data?.detail === "string") {
      return data.detail;
    }

    if (typeof data?.message === "string") {
      return data.message;
    }

    const errorFields = [
      "email",
      "password",
      "password_confirm",
      "confirmPassword",
      "name",
      "full_name",
      "first_name",
      "last_name",
      "non_field_errors",
    ];

    for (const field of errorFields) {
      const fieldError = data?.[field];

      if (typeof fieldError === "string") {
        return fieldError;
      }

      if (Array.isArray(fieldError) && fieldError.length > 0) {
        return String(fieldError[0]);
      }
    }

    if (typeof err?.message === "string") {
      return err.message;
    }

    return "Unable to create your account. Please try again.";
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (isSubmitting) return;

    setError("");

    if (!validateForm()) return;

    setLoading(true);

    try {
      if (typeof register !== "function") {
        throw new Error(
          "Registration is currently unavailable. Please try again later."
        );
      }

      await register({
        full_name: form.full_name.trim(),
        email: form.email.trim().toLowerCase(),
        password: form.password,
        password_confirm: form.confirmPassword,
      });

      navigate("/login", {
        replace: true,
        state: {
          registered: true,
        },
      });

    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };  return (
    <div className="h-dvh min-h-dvh overflow-y-auto grid grid-cols-1 lg:grid-cols-12 bg-white text-[#141413] antialiased">

      <aside className="lg:col-span-6 bg-[#F7F7F5] border-b border-[#E5E5E3] lg:border-b-0 lg:border-r lg:border-[#E5E5E3] p-6 lg:p-16 flex flex-col justify-center">

        <div className="hidden lg:flex items-center justify-between">
          <span className="font-mono text-xs uppercase tracking-[0.66px] text-[#78716C]">
            MULTI-TENANT PUBLISHING PLATFORM
          </span>
        </div>

        <div className="flex flex-col gap-3 lg:my-auto lg:py-12">

          <Link
            to="/"
            aria-label="Galleonry home"
            className="font-['Newsreader'] text-[28px] leading-[34px] lg:text-[52px] lg:leading-[58px] tracking-[-1.3px] font-normal text-[#141413] hover:text-[#B83A2D] transition-colors duration-150 cursor-pointer"
          >
            Galleonry
          </Link>

          <p className="font-['Inter'] text-sm lg:text-base leading-6 text-[#57534E] max-w-prose">
            Create independent publications, assign clear editorial roles across Authors and Editors, and manage every draft from pitch to public edition. Built for multi-tenant newsrooms running writing and review workflows from first draft to final issue.
          </p>

        </div>

      </aside>

      <main className="lg:col-span-6 bg-white px-6 py-10 lg:p-16 flex flex-col justify-center">

        <div className="w-full mx-auto flex flex-col gap-7 max-w-[400px]">

          <div className="flex items-center border-b border-[#D1D5DB]">

            <Link
              to="/login"
              className="flex-1 text-center pb-3 -mb-px border-b-2 border-transparent text-[#57534E] hover:text-[#18181B] hover:border-[#D1D5DB] font-['Inter'] text-[15px] font-medium tracking-[0.1px] transition-colors duration-150"
            >
              Sign in
            </Link>

            <Link
              to="/register"
              aria-current="page"
              className="flex-1 text-center pb-3 -mb-px border-b-2 border-[#18181B] text-[#18181B] font-['Inter'] text-[15px] font-medium tracking-[0.1px]"
            >
              Create account
            </Link>

          </div>

          <div className="flex flex-col gap-5">

            {error && (
              <div
                className="flex items-start gap-3 border border-red-200 bg-red-50 p-3 text-sm text-red-700 rounded-sm"
                role="alert"
                aria-live="assertive"
              >
                <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <form
              onSubmit={handleSubmit}
              noValidate
              className="flex flex-col gap-5"
            >
              <div className="flex flex-col gap-2 w-full">

                <label
                  htmlFor="register-name"
                  className="font-['Inter'] text-sm font-medium text-[#141413]"
                >
                  Full name
                </label>

                <input
                  id="register-name"
                  name="full_name"
                  type="text"
                  autoComplete="name"
                  value={form.full_name}
                  onChange={handleChange}
                  disabled={isSubmitting}
                  required
                  aria-invalid={Boolean(validationErrors.full_name)}
                  aria-describedby={
                    validationErrors.full_name
                      ? "register-name-error"
                      : undefined
                  }
                  className={`w-full min-h-[48px] px-3 py-3 font-['Inter'] text-base bg-white text-[#141413] border rounded-sm outline-none transition-colors focus:border-[#B83A2D] focus:ring-1 focus:ring-[#B83A2D] disabled:bg-[#F7F7F5] ${
                    validationErrors.full_name
                      ? "border-red-500"
                      : "border-[#D1D5DB]"
                  }`}
                />

                {validationErrors.full_name && (
                  <p
                    id="register-name-error"
                    className="text-xs text-red-600"
                  >
                    {validationErrors.full_name}
                  </p>
                )}

              </div>

              <div className="flex flex-col gap-2 w-full">

                <label
                  htmlFor="register-email"
                  className="font-['Inter'] text-sm font-medium text-[#141413]"
                >
                  Email address
                </label>

                <input
                  id="register-email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  inputMode="email"
                  value={form.email}
                  onChange={handleChange}
                  disabled={isSubmitting}
                  required
                  aria-invalid={Boolean(validationErrors.email)}
                  aria-describedby={
                    validationErrors.email
                      ? "register-email-error"
                      : undefined
                  }
                  className={`w-full min-h-[48px] px-3 py-3 font-['Inter'] text-base bg-white text-[#141413] border rounded-sm outline-none transition-colors focus:border-[#B83A2D] focus:ring-1 focus:ring-[#B83A2D] disabled:bg-[#F7F7F5] ${
                    validationErrors.email
                      ? "border-red-500"
                      : "border-[#D1D5DB]"
                  }`}
                />

                {validationErrors.email && (
                  <p
                    id="register-email-error"
                    className="text-xs text-red-600"
                  >
                    {validationErrors.email}
                  </p>
                )}

              </div>              
              <div className="flex flex-col gap-2 w-full">

                <label
                  htmlFor="register-password"
                  className="font-['Inter'] text-sm font-medium text-[#141413]"
                >
                  Password
                </label>

                <div className="relative">

                  <input
                    id="register-password"
                    name="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="new-password"
                    value={form.password}
                    onChange={handleChange}
                    disabled={isSubmitting}
                    required
                    aria-invalid={Boolean(validationErrors.password)}
                    aria-describedby={
                      validationErrors.password
                        ? "register-password-error"
                        : "password-helper"
                    }
                    className={`w-full min-h-[48px] px-3 py-3 pr-12 font-['Inter'] text-base bg-white text-[#141413] border rounded-sm outline-none transition-colors focus:border-[#B83A2D] focus:ring-1 focus:ring-[#B83A2D] disabled:bg-[#F7F7F5] ${
                      validationErrors.password
                        ? "border-red-500"
                        : "border-[#D1D5DB]"
                    }`}
                  />

                  <button
                    type="button"
                    onClick={() =>
                      setShowPassword((previous) => !previous)
                    }
                    disabled={isSubmitting}
                    aria-label={
                      showPassword ? "Hide password" : "Show password"
                    }
                    aria-pressed={showPassword}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-[#57534E] hover:text-[#141413] transition-colors disabled:opacity-50"
                  >
                    {showPassword ? (
                      <EyeOff
                        className="w-5 h-5"
                        aria-hidden="true"
                      />
                    ) : (
                      <Eye
                        className="w-5 h-5"
                        aria-hidden="true"
                      />
                    )}
                  </button>

                </div>

                <p
                  id="password-helper"
                  className={`flex items-center gap-1 text-xs transition-colors ${
                    passwordMeetsRequirement
                      ? "text-[#15803D]"
                      : "text-[#71717A]"
                  }`}
                >
                  {passwordMeetsRequirement && (
                    <CheckCircle2 className="w-3.5 h-3.5" />
                  )}

                  Minimum 8 characters
                </p>

                {validationErrors.password && (
                  <p
                    id="register-password-error"
                    className="text-xs text-red-600"
                  >
                    {validationErrors.password}
                  </p>
                )}

              </div> 
              <div className="flex flex-col gap-2 w-full">

                <label
                  htmlFor="register-confirm-password"
                  className="font-['Inter'] text-sm font-medium text-[#141413]"
                >
                  Confirm password
                </label>

                <div className="relative">

                  <input
                    id="register-confirm-password"
                    name="confirmPassword"
                    type={showConfirmPassword ? "text" : "password"}
                    autoComplete="new-password"
                    value={form.confirmPassword}
                    onChange={handleChange}
                    disabled={isSubmitting}
                    required
                    aria-invalid={Boolean(validationErrors.confirmPassword)}
                    aria-describedby={
                      validationErrors.confirmPassword
                        ? "register-confirm-password-error"
                        : undefined
                    }
                    className={`w-full min-h-[48px] px-3 py-3 pr-12 font-['Inter'] text-base bg-white text-[#141413] border rounded-sm outline-none transition-colors focus:border-[#B83A2D] focus:ring-1 focus:ring-[#B83A2D] disabled:bg-[#F7F7F5] ${
                      validationErrors.confirmPassword
                        ? "border-red-500"
                        : "border-[#D1D5DB]"
                    }`}
                  />

                  <button
                    type="button"
                    onClick={() =>
                      setShowConfirmPassword((previous) => !previous)
                    }
                    disabled={isSubmitting}
                    aria-label={
                      showConfirmPassword
                        ? "Hide password confirmation"
                        : "Show password confirmation"
                    }
                    aria-pressed={showConfirmPassword}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-[#57534E] hover:text-[#141413] transition-colors disabled:opacity-50"
                  >
                    {showConfirmPassword ? (
                      <EyeOff
                        className="w-5 h-5"
                        aria-hidden="true"
                      />
                    ) : (
                      <Eye
                        className="w-5 h-5"
                        aria-hidden="true"
                      />
                    )}
                  </button>

                </div>

                {validationErrors.confirmPassword && (
                  <p
                    id="register-confirm-password-error"
                    className="text-xs text-red-600"
                  >
                    {validationErrors.confirmPassword}
                  </p>
                )}

              </div>

              <button
                type="submit"
                disabled={isSubmitting}
                className="w-full min-h-[48px] inline-flex items-center justify-center gap-2 bg-[#141413] text-white hover:bg-[#B83A2D] font-['Inter'] text-base font-medium tracking-[0.1px] px-4 py-3 rounded-sm border border-[#141413] hover:border-[#B83A2D] transition-colors duration-150 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#B83A2D] disabled:cursor-not-allowed disabled:opacity-60"
              >
                {isSubmitting ? (
                  <>
                    <LoaderCircle className="w-5 h-5 animate-spin" />
                    Creating account...
                  </>
                ) : (
                  "Create account"
                )}
              </button>

            </form>

            <p className="text-center font-['Inter'] text-sm text-[#57534E]">
              Already have an account?{" "}
              <Link
                to="/login"
                className="font-semibold text-[#141413] underline-offset-4 hover:underline transition-colors"
              >
                Sign in
              </Link>
            </p>

          </div>

        </div>

      </main>

    </div>
  );
}

export default Register;