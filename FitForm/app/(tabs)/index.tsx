import React, { useState, useEffect, useRef } from 'react';
import { StyleSheet, Text, View, SafeAreaView, StatusBar, Image, TouchableOpacity, Alert, ImageBackground } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient'; // Optional: If this crashes, remove Line 2 and Line 106/133

export default function App() {
  const [screen, setScreen] = useState('HOME'); 
  const [selectedExercise, setSelectedExercise] = useState(null);
  const [target, setTarget] = useState(0);
  const [stats, setStats] = useState({ reps: 0, form: 'Ready', calories: 0, completed: false });
  const [summary, setSummary] = useState({ reps: 0, calories: 0, avg_form: '-' });
  
  // --- CONFIG: UPDATE IP! ---
  const BASE_URL = "http://172.16.44.75:5000"; 

  const hasFinished = useRef(false);

  // Exercise Data with Images
  const EXERCISES = [
    { id: 'pushups', title: 'PUSH UPS', img: 'https://images.unsplash.com/photo-1598971639058-211a74a96aea?w=800&q=80' },
    { id: 'squats', title: 'SQUATS', img: 'https://images.unsplash.com/photo-1574680096141-1cddd32e24d7?w=800&q=80' },
    { id: 'lunges', title: 'LUNGES', img: 'https://images.unsplash.com/photo-1571019614242-c5c5dee9f50b?w=800&q=80' },
    { id: 'plank', title: 'PLANK', img: 'https://images.unsplash.com/photo-1517836357463-d25dfeac3438?w=800&q=80' },
  ];

  const startWorkout = async (exercise, levelTarget) => {
    try {
      await fetch(`${BASE_URL}/set_mode`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode: exercise, target: levelTarget })
      });
      setSelectedExercise(exercise);
      setTarget(levelTarget);
      hasFinished.current = false;
      setScreen('WORKOUT');
    } catch (e) {
      Alert.alert("Error", "Check Python Script Connection");
    }
  };

  const finishWorkout = async () => {
    if (hasFinished.current) return;
    hasFinished.current = true;
    try {
      const res = await fetch(`${BASE_URL}/summary`);
      const data = await res.json();
      setSummary(data);
      setScreen('SUMMARY');
    } catch (e) { setScreen('HOME'); }
  };

  useEffect(() => {
    let interval;
    if (screen === 'WORKOUT') {
      interval = setInterval(async () => {
        try {
          const res = await fetch(`${BASE_URL}/stats`);
          const data = await res.json();
          setStats(data);
          if (data.completed) { clearInterval(interval); finishWorkout(); }
        } catch (e) {}
      }, 150);
    }
    return () => clearInterval(interval);
  }, [screen]);

  // --- SCREENS ---

  const renderHome = () => (
    <View style={styles.container}>
      <Text style={styles.appTitle}>FITFORM <Text style={styles.accent}>AI</Text></Text>
      <Text style={styles.subTitle}>CHOOSE YOUR WORKOUT</Text>
      
      <View style={styles.grid}>
        {EXERCISES.map((ex) => (
          <TouchableOpacity key={ex.id} activeOpacity={0.8} style={styles.card} onPress={() => { setSelectedExercise(ex.id); setScreen('LEVEL'); }}>
            <ImageBackground source={{ uri: ex.img }} style={styles.cardImage} imageStyle={{ borderRadius: 16 }}>
              <View style={styles.cardOverlay}>
                <Text style={styles.cardTitle}>{ex.title}</Text>
              </View>
            </ImageBackground>
          </TouchableOpacity>
        ))}
      </View>
    </View>
  );

  const renderLevel = () => {
    const isPlank = selectedExercise === 'plank';
    const levels = isPlank 
      ? [{ l: 'BEGINNER', t: 15 }, { l: 'INTERMEDIATE', t: 45 }, { l: 'PRO', t: 90 }]
      : [{ l: 'BEGINNER', t: 5 }, { l: 'INTERMEDIATE', t: 15 }, { l: 'PRO', t: 30 }];

    return (
      <View style={styles.container}>
        <Text style={styles.levelHeader}>{selectedExercise.toUpperCase()}</Text>
        <Text style={styles.subTitle}>SELECT DIFFICULTY</Text>
        
        <View style={styles.levelContainer}>
          {levels.map((item, index) => (
            <TouchableOpacity key={item.l} style={[styles.levelBtn, index === 2 && styles.levelBtnPro]} onPress={() => startWorkout(selectedExercise, item.t)}>
              <Text style={[styles.levelTitle, index === 2 && { color: 'black' }]}>{item.l}</Text>
              <Text style={[styles.levelSub, index === 2 && { color: '#333' }]}>{item.t} {isPlank ? 'SECONDS' : 'REPS'}</Text>
            </TouchableOpacity>
          ))}
        </View>
        <TouchableOpacity onPress={() => setScreen('HOME')}><Text style={styles.backLink}>CANCEL</Text></TouchableOpacity>
      </View>
    );
  };

  const renderWorkout = () => (
    <View style={styles.fullScreen}>
      {/* Video Background */}
      <Image source={{ uri: `${BASE_URL}/video_feed` }} style={styles.video} resizeMode="cover" />
      
      {/* HUD Overlay */}
      <SafeAreaView style={styles.overlay}>
        <View style={styles.topBar}>
          <View style={styles.liveTag}><Text style={styles.liveText}>● LIVE AI</Text></View>
          <Text style={styles.targetTag}>GOAL: {target}</Text>
        </View>

        <View style={styles.centerRegion}>
          <Text style={[styles.formBig, { color: stats.form.includes('Good') || stats.form.includes('Perfect') ? '#CCFF00' : '#FF3366' }]}>
            {stats.form.toUpperCase()}
          </Text>
        </View>

        <View style={styles.bottomHud}>
          <View style={styles.statCol}>
            <Text style={styles.statLabel}>{selectedExercise === 'plank' ? 'TIME' : 'REPS'}</Text>
            <Text style={styles.statNum}>{stats.reps}</Text>
          </View>
          <View style={styles.divider} />
          <View style={styles.statCol}>
            <Text style={styles.statLabel}>KCAL</Text>
            <Text style={styles.statNum}>{stats.calories}</Text>
          </View>
        </View>

        <TouchableOpacity style={styles.stopBtn} onPress={finishWorkout}>
          <Text style={styles.stopText}>END SESSION</Text>
        </TouchableOpacity>
      </SafeAreaView>
    </View>
  );

  const renderSummary = () => (
    <View style={styles.container}>
      <Text style={styles.successTitle}>WORKOUT COMPLETE</Text>
      
      <View style={styles.summaryBox}>
        <View style={styles.sumRow}>
          <Text style={styles.sumLabel}>TOTAL REPS</Text>
          <Text style={styles.sumValue}>{summary.reps}</Text>
        </View>
        <View style={styles.sumRow}>
          <Text style={styles.sumLabel}>CALORIES</Text>
          <Text style={styles.sumValue}>{summary.calories}</Text>
        </View>
        <View style={styles.sumRow}>
          <Text style={styles.sumLabel}>AVG FORM</Text>
          <Text style={[styles.sumValue, { color: '#CCFF00', fontSize: 20 }]}>{summary.avg_form.toUpperCase()}</Text>
        </View>
      </View>

      <TouchableOpacity style={styles.homeBtn} onPress={() => setScreen('HOME')}>
        <Text style={styles.homeBtnText}>START NEW WORKOUT</Text>
      </TouchableOpacity>
    </View>
  );

  return (
    <SafeAreaView style={styles.main}>
      <StatusBar barStyle="light-content" />
      {screen === 'HOME' && renderHome()}
      {screen === 'LEVEL' && renderLevel()}
      {screen === 'WORKOUT' && renderWorkout()}
      {screen === 'SUMMARY' && renderSummary()}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  main: { flex: 1, backgroundColor: '#050505' },
  container: { flex: 1, padding: 20, justifyContent: 'center' },
  
  // TYPOGRAPHY
  appTitle: { fontSize: 40, fontWeight: '900', color: 'white', textAlign: 'center', letterSpacing: 1 },
  accent: { color: '#CCFF00' },
  subTitle: { fontSize: 14, color: '#888', textAlign: 'center', marginBottom: 30, letterSpacing: 2 },

  // HOME CARDS
  grid: { gap: 15 },
  card: { height: 120, borderRadius: 16, overflow: 'hidden' },
  cardImage: { width: '100%', height: '100%', justifyContent: 'center' },
  cardOverlay: { backgroundColor: 'rgba(0,0,0,0.5)', flex: 1, justifyContent: 'center', alignItems: 'center' },
  cardTitle: { color: 'white', fontSize: 28, fontWeight: '800', fontStyle: 'italic', letterSpacing: 3 },

  // LEVEL SCREEN
  levelHeader: { fontSize: 36, color: 'white', fontWeight: 'bold', textAlign: 'center', marginBottom: 10 },
  levelContainer: { gap: 15, marginBottom: 40 },
  levelBtn: { backgroundColor: '#222', padding: 20, borderRadius: 12, borderLeftWidth: 4, borderLeftColor: '#444' },
  levelBtnPro: { backgroundColor: '#CCFF00', borderLeftColor: 'white' },
  levelTitle: { color: 'white', fontSize: 22, fontWeight: 'bold' },
  levelSub: { color: '#666', fontSize: 14, fontWeight: '600', marginTop: 4 },
  backLink: { color: '#666', textAlign: 'center', fontSize: 16, textDecorationLine: 'underline' },

  // WORKOUT HUD
  fullScreen: { flex: 1 },
  video: { ...StyleSheet.absoluteFillObject },
  overlay: { flex: 1, justifyContent: 'space-between', padding: 20 },
  topBar: { flexDirection: 'row', justifyContent: 'space-between', marginTop: 10 },
  liveTag: { backgroundColor: 'red', paddingHorizontal: 10, paddingVertical: 4, borderRadius: 4 },
  liveText: { color: 'white', fontWeight: 'bold', fontSize: 12 },
  targetTag: { color: 'white', fontWeight: 'bold', fontSize: 14, backgroundColor: 'rgba(0,0,0,0.6)', padding: 6, borderRadius: 4 },
  
  centerRegion: { alignItems: 'center' },
  formBig: { fontSize: 42, fontWeight: '900', textAlign: 'center', textShadowColor: 'black', textShadowRadius: 10 },

  bottomHud: { flexDirection: 'row', backgroundColor: 'rgba(10,10,10,0.9)', borderRadius: 20, padding: 20, borderColor: '#333', borderWidth: 1 },
  statCol: { flex: 1, alignItems: 'center' },
  statLabel: { color: '#888', fontSize: 12, fontWeight: '700', letterSpacing: 1 },
  statNum: { color: 'white', fontSize: 36, fontWeight: '900' },
  divider: { width: 1, backgroundColor: '#333' },
  
  stopBtn: { alignSelf: 'center', padding: 15 },
  stopText: { color: '#FF3366', fontWeight: 'bold', letterSpacing: 1 },

  // SUMMARY
  successTitle: { fontSize: 32, fontWeight: '900', color: 'white', textAlign: 'center', marginBottom: 40 },
  summaryBox: { backgroundColor: '#111', padding: 30, borderRadius: 24, gap: 20, borderColor: '#222', borderWidth: 1 },
  sumRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  sumLabel: { color: '#888', fontSize: 16, fontWeight: '600' },
  sumValue: { color: 'white', fontSize: 24, fontWeight: 'bold' },
  homeBtn: { marginTop: 40, backgroundColor: '#CCFF00', padding: 20, borderRadius: 100, alignItems: 'center' },
  homeBtnText: { color: 'black', fontSize: 16, fontWeight: '900', letterSpacing: 1 },
});