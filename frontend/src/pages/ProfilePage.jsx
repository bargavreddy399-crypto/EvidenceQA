import React, { useState } from 'react'
import { User, Save, Lock, Loader2 } from 'lucide-react'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'

export default function ProfilePage() {
  const { user, setUser } = useAuth()
  const toast = useToast()

  const [profile, setProfile] = useState({
    full_name: user?.full_name || '',
    institution: user?.institution || '',
    bio: user?.bio || '',
  })
  const [savingProfile, setSavingProfile] = useState(false)

  const [passwords, setPasswords] = useState({
    current_password: '',
    new_password: '',
    confirm_password: '',
  })
  const [savingPwd, setSavingPwd] = useState(false)

  const handleProfileSave = async (e) => {
    e.preventDefault()
    setSavingProfile(true)
    try {
      const updated = await apiRequest('/api/auth/profile', {
        method: 'PUT',
        body: profile,
      })
      setUser(updated)
      toast.success('Profile updated successfully.')
    } catch (err) {
      toast.error(err.message || 'Could not update profile.')
    } finally {
      setSavingProfile(false)
    }
  }

  const handlePasswordChange = async (e) => {
    e.preventDefault()
    if (passwords.new_password.length < 6) {
      return toast.warning('New password must be at least 6 characters.')
    }
    if (passwords.new_password !== passwords.confirm_password) {
      return toast.warning('New passwords do not match.')
    }
    setSavingPwd(true)
    try {
      await apiRequest('/api/auth/password', {
        method: 'PUT',
        body: {
          current_password: passwords.current_password,
          new_password: passwords.new_password,
        },
      })
      toast.success('Password changed successfully.')
      setPasswords({ current_password: '', new_password: '', confirm_password: '' })
    } catch (err) {
      toast.error(err.message || 'Password update failed.')
    } finally {
      setSavingPwd(false)
    }
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold text-navy-900 dark:text-white">User Profile</h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Manage your account details and security credentials. Passwords are always stored as salted bcrypt hashes.
        </p>
      </div>

      {/* Account Summary */}
      <div className="card p-6 flex items-center gap-4">
        <div className="flex h-14 w-14 items-center justify-center rounded-full bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300 font-bold text-xl">
          {(user?.full_name || 'U').charAt(0).toUpperCase()}
        </div>
        <div>
          <div className="text-lg font-bold text-navy-900 dark:text-white">{user?.full_name}</div>
          <div className="text-sm text-slate-600 dark:text-slate-400">{user?.email}</div>
          <div className="mt-1 text-xs text-slate-400">
            Role: <span className="capitalize">{user?.role}</span> &bull; Member since{' '}
            {user?.created_at ? new Date(user.created_at).toLocaleDateString() : '—'}
          </div>
        </div>
      </div>

      {/* Profile Form */}
      <form onSubmit={handleProfileSave} className="card p-6 space-y-4">
        <div className="flex items-center gap-2 text-base font-semibold text-navy-900 dark:text-white">
          <User className="h-4 w-4 text-indigo-600 dark:text-indigo-400" /> Profile Information
        </div>
        <div>
          <label className="label-text" htmlFor="prof-name">Full Name</label>
          <input
            id="prof-name"
            type="text"
            required
            className="input-field"
            value={profile.full_name}
            onChange={(e) => setProfile({ ...profile, full_name: e.target.value })}
          />
        </div>
        <div>
          <label className="label-text" htmlFor="prof-inst">Institution / Department</label>
          <input
            id="prof-inst"
            type="text"
            className="input-field"
            placeholder="e.g., Department of Computer Science"
            value={profile.institution}
            onChange={(e) => setProfile({ ...profile, institution: e.target.value })}
          />
        </div>
        <div>
          <label className="label-text" htmlFor="prof-bio">Bio</label>
          <textarea
            id="prof-bio"
            rows={3}
            className="input-field"
            placeholder="Research interests or project role..."
            value={profile.bio}
            onChange={(e) => setProfile({ ...profile, bio: e.target.value })}
          />
        </div>
        <div className="flex justify-end">
          <button type="submit" disabled={savingProfile} className="btn-primary">
            {savingProfile ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Save Profile
          </button>
        </div>
      </form>

      {/* Password Form */}
      <form onSubmit={handlePasswordChange} className="card p-6 space-y-4">
        <div className="flex items-center gap-2 text-base font-semibold text-navy-900 dark:text-white">
          <Lock className="h-4 w-4 text-indigo-600 dark:text-indigo-400" /> Change Password
        </div>
        <div>
          <label className="label-text" htmlFor="cur-pwd">Current Password</label>
          <input
            id="cur-pwd"
            type="password"
            required
            className="input-field"
            value={passwords.current_password}
            onChange={(e) => setPasswords({ ...passwords, current_password: e.target.value })}
          />
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="label-text" htmlFor="new-pwd">New Password</label>
            <input
              id="new-pwd"
              type="password"
              required
              minLength={6}
              className="input-field"
              value={passwords.new_password}
              onChange={(e) => setPasswords({ ...passwords, new_password: e.target.value })}
            />
          </div>
          <div>
            <label className="label-text" htmlFor="conf-pwd">Confirm New Password</label>
            <input
              id="conf-pwd"
              type="password"
              required
              minLength={6}
              className="input-field"
              value={passwords.confirm_password}
              onChange={(e) => setPasswords({ ...passwords, confirm_password: e.target.value })}
            />
          </div>
        </div>
        <div className="flex justify-end">
          <button type="submit" disabled={savingPwd} className="btn-secondary">
            {savingPwd ? <Loader2 className="h-4 w-4 animate-spin" /> : <Lock className="h-4 w-4" />}
            Update Password
          </button>
        </div>
      </form>
    </div>
  )
}
