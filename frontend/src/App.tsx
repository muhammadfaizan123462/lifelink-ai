import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { useAuth } from './auth'
import { useLang } from './i18n'
import Home from './pages/Home'
import Login from './pages/Login'
import Register from './pages/Register'
import Profile from './pages/Profile'
import BloodHome from './pages/BloodHome'
import RegisterDonor from './pages/RegisterDonor'
import RequestBlood from './pages/RequestBlood'
import FindDonors from './pages/FindDonors'
import BloodRequestDetails from './pages/BloodRequestDetails'
import HospitalFinder from './pages/HospitalFinder'
import HospitalDetails from './pages/HospitalDetails'
import HospitalDashboard from './pages/HospitalDashboard'
import HospitalInventory from './pages/HospitalInventory'
import Emergency from './pages/Emergency'
import CommunitiesHub from './pages/CommunitiesHub'
import CommunityFeed from './pages/CommunityFeed'
import GroupPage from './pages/GroupPage'
import CreatePost from './pages/CreatePost'
import PostDetails from './pages/PostDetails'
import OrganizationProfile from './pages/OrganizationProfile'
import VolunteerCampaigns from './pages/VolunteerCampaigns'
import ModerationDashboard from './pages/ModerationDashboard'
import HealthLab from './pages/HealthLab'
import Screener from './pages/Screener'
import Disease from './pages/Disease'
import Marketplace from './pages/Marketplace'
import MarketplaceNew from './pages/MarketplaceNew'
import MarketplaceItem from './pages/MarketplaceItem'
import Organ from './pages/Organ'
import Chat from './pages/Chat'
import ChatRoom from './pages/ChatRoom'
import Admin from './pages/Admin'
import Notifications from './pages/Notifications'
// Phase 2 — healthcare ecosystem
import Services from './pages/Services'
import Doctors from './pages/Doctors'
import Appointments from './pages/Appointments'
import PharmacyPage from './pages/Pharmacy'
import Labs from './pages/Labs'
import Ambulance from './pages/Ambulance'
import FirstAid from './pages/FirstAid'
import MyHealth from './pages/MyHealth'
import Family from './pages/Family'
import Learn from './pages/Learn'
import HelpRequests from './pages/HelpRequests'
import BloodDrives from './pages/BloodDrives'
import MaternalChild from './pages/MaternalChild'
import ElderlyCare from './pages/ElderlyCare'
// Phase 3 — intelligence
import Assistant from './pages/Assistant'
import Timeline from './pages/Timeline'
import MentalHealth from './pages/MentalHealth'
import Privacy from './pages/Privacy'

function Protected({ children }: { children: JSX.Element }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="card" role="status" aria-label="Loading"><div className="skeleton h-6 w-1/2 mb-3" /><div className="skeleton h-4 w-full mb-2" /><div className="skeleton h-4 w-3/4" /></div>
  if (!user) return <Navigate to="/login" replace />
  return children
}

export default function App() {
  const { t } = useLang()
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/profile" element={<Protected><Profile /></Protected>} />
        {/* 16 contract pages */}
        <Route path="/blood" element={<BloodHome />} />
        <Route path="/blood/register" element={<Protected><RegisterDonor /></Protected>} />
        <Route path="/blood/request" element={<Protected><RequestBlood /></Protected>} />
        <Route path="/blood/find" element={<FindDonors />} />
        <Route path="/blood/donors" element={<Navigate to="/blood/find" replace />} />
        <Route path="/blood/requests/:id" element={<BloodRequestDetails />} />
        <Route path="/hospitals" element={<HospitalFinder />} />
        <Route path="/hospitals/:id" element={<HospitalDetails />} />
        <Route path="/hospitals/:id/dashboard" element={<Protected><HospitalDashboard /></Protected>} />
        <Route path="/hospitals/:id/inventory" element={<Protected><HospitalInventory /></Protected>} />
        <Route path="/emergency" element={<Emergency />} />
        <Route path="/community" element={<CommunitiesHub />} />
        <Route path="/community/blood" element={<CommunityFeed kind="blood" />} />
        <Route path="/community/organ" element={<CommunityFeed kind="organ" />} />
        <Route path="/community/groups/:id" element={<GroupPage />} />
        <Route path="/community/new" element={<Protected><CreatePost /></Protected>} />
        <Route path="/community/:id" element={<PostDetails />} />
        <Route path="/org/:id" element={<OrganizationProfile />} />
        <Route path="/campaigns" element={<VolunteerCampaigns />} />
        <Route path="/services" element={<Services />} />
        <Route path="/doctors" element={<Doctors />} />
        <Route path="/appointments" element={<Protected><Appointments /></Protected>} />
        <Route path="/pharmacy" element={<PharmacyPage />} />
        <Route path="/labs" element={<Labs />} />
        <Route path="/ambulance" element={<Ambulance />} />
        <Route path="/first-aid" element={<FirstAid />} />
        <Route path="/my-health" element={<Protected><MyHealth /></Protected>} />
        <Route path="/family" element={<Protected><Family /></Protected>} />
        <Route path="/learn" element={<Learn />} />
        <Route path="/help" element={<HelpRequests />} />
        <Route path="/drives" element={<BloodDrives />} />
        <Route path="/maternal" element={<MaternalChild />} />
        <Route path="/elderly" element={<ElderlyCare />} />
        {/* Phase 3 — intelligence: assistant + timeline + privacy need a
            signed-in user; mental-health support is public information. */}
        <Route path="/assistant" element={<Protected><Assistant /></Protected>} />
        <Route path="/timeline" element={<Protected><Timeline /></Protected>} />
        <Route path="/mental-health" element={<MentalHealth />} />
        <Route path="/privacy" element={<Protected><Privacy /></Protected>} />
        <Route path="/admin/moderation" element={<Protected><ModerationDashboard /></Protected>} />
        {/* Extra routes */}
        <Route path="/health-lab" element={<HealthLab />} />
        <Route path="/health-lab/:id" element={<Screener />} />
        <Route path="/disease" element={<Disease />} />
        <Route path="/marketplace" element={<Marketplace />} />
        <Route path="/marketplace/new" element={<Protected><MarketplaceNew /></Protected>} />
        <Route path="/marketplace/:id" element={<MarketplaceItem />} />
        <Route path="/organ" element={<Organ />} />
        <Route path="/chat" element={<Protected><Chat /></Protected>} />
        <Route path="/chat/:id" element={<Protected><ChatRoom /></Protected>} />
        <Route path="/admin" element={<Protected><Admin /></Protected>} />
        <Route path="/notifications" element={<Protected><Notifications /></Protected>} />
        <Route path="*" element={<div className="card"><h1 className="section-title">{t('common.pageNotFound')}</h1><p className="text-sm text-gray-500">{t('common.pageNotFoundBody')}</p></div>} />
      </Route>
    </Routes>
  )
}
