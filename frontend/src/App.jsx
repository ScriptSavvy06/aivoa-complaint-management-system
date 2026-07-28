import { useEffect } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import ComplaintForm from './components/ComplaintForm';
import ComplaintRegister from './components/ComplaintRegister';
import Header from './components/Header';
import IntakeAssistant from './components/IntakeAssistant';
import RiskAssessment from './components/RiskAssessment';
import Toasts from './components/Toasts';
import {
  fetchComplaints,
  fetchStats,
  fetchVocabularies,
} from './store/complaintSlice';

export default function App() {
  const dispatch = useDispatch();
  const assessment = useSelector((s) => s.intake.assessment);
  const running = useSelector((s) => s.intake.running);

  useEffect(() => {
    dispatch(fetchVocabularies());
    dispatch(fetchComplaints());
    dispatch(fetchStats());
  }, [dispatch]);

  return (
    <>
      <Header />
      <main className="shell">
        <div className="workspace">
          <ComplaintForm />
          <IntakeAssistant />
        </div>

        {(assessment || running) && <RiskAssessment />}

        <ComplaintRegister />
      </main>
      <Toasts />
    </>
  );
}
