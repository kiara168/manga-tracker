// Mobile version using React Native
import React, { useState } from 'react';
import { View, Text, Button, FlatList, StyleSheet } from 'react-native';
import DocumentPicker from 'react-native-document-picker';
import axios from 'axios';

const App = () => {
  const [mangaList, setMangaList] = useState([]);
  
  const pickHistoryFile = async () => {
    try {
      const result = await DocumentPicker.pick({
        type: [DocumentPicker.types.json],
      });
      
      const formData = new FormData();
      formData.append('file', result);
      
      const response = await axios.post('http://your-api/upload/history', formData);
      setMangaList(response.data.manga_list);
    } catch (err) {
      console.error(err);
    }
  };
  
  return (
    <View style={styles.container}>
      <Text style={styles.title}>📚 MangaTracker</Text>
      <Button title="Import History.json" onPress={pickHistoryFile} />
      <FlatList
        data={mangaList}
        keyExtractor={(item) => item.url}
        renderItem={({ item }) => (
          <View style={styles.item}>
            <Text style={styles.title}>{item.title}</Text>
            <Text>Chapter: {item.last_chapter}</Text>
          </View>
        )}
      />
    </View>
  );
};