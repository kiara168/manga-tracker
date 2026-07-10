// App.tsx - Main React Component
import React, { useState } from 'react';
import axios from 'axios';
import { Upload, Table, Button, Card, Input, Select, message } from 'antd';
import { UploadOutlined, SearchOutlined } from '@ant-design/icons';
import './App.css';

interface MangaEntry {
  title: string;
  last_chapter: string;
  last_read_date: string;
  source: string;
  domain: string;
  url: string;
}

interface MangaSite {
  site_name: string;
  site_url: string;
  manga_url: string;
  chapter_url?: string;
  language: string;
  available: boolean;
}

const API_URL = 'http://localhost:8000/api';

function App() {
  const [mangaList, setMangaList] = useState<MangaEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [language, setLanguage] = useState('en');

  // Upload history file
  const handleHistoryUpload = async (file: File) => {
    setLoading(true);
    const formData = new FormData();
    formData.append('file', file);
    
    try {
      const response = await axios.post(`${API_URL}/upload/history`, formData);
      setMangaList(response.data.manga_list);
      message.success(`Found ${response.data.unique_manga} manga titles!`);
    } catch (error) {
      message.error('Failed to parse history file');
    }
    setLoading(false);
  };

  // Upload bookmarks file
  const handleBookmarksUpload = async (file: File) => {
    setLoading(true);
    const formData = new FormData();
    formData.append('file', file);
    
    try {
      const response = await axios.post(`${API_URL}/upload/bookmarks`, formData);
      setMangaList(response.data.manga_list);
      message.success(`Found ${response.data.total_entries} bookmarks!`);
    } catch (error) {
      message.error('Failed to parse bookmarks file');
    }
    setLoading(false);
  };

  // Upload both files
  const handleBothUpload = async (historyFile: File, bookmarksFile: File) => {
    setLoading(true);
    const formData = new FormData();
    formData.append('history_file', historyFile);
    formData.append('bookmarks_file', bookmarksFile);
    
    try {
      const response = await axios.post(`${API_URL}/upload/both`, formData);
      setMangaList(response.data.manga_list);
      message.success(`Found ${response.data.unique_manga} total manga!`);
    } catch (error) {
      message.error('Failed to parse files');
    }
    setLoading(false);
  };

  // Search for working sites
  const handleSearchSites = async (title: string) => {
    try {
      const response = await axios.get(`${API_URL}/search`, {
        params: { title, language }
      });
      
      // Show sites in modal or expandable row
      console.log(response.data.sites);
      message.info(`Found ${response.data.sites.length} sites`);
    } catch (error) {
      message.error('Failed to search for sites');
    }
  };

  // Columns for manga table
  const columns = [
    {
      title: 'Manga Title',
      dataIndex: 'title',
      key: 'title',
      sorter: (a: MangaEntry, b: MangaEntry) => a.title.localeCompare(b.title)
    },
    {
      title: 'Last Chapter',
      dataIndex: 'last_chapter',
      key: 'last_chapter',
      width: 120
    },
    {
      title: 'Last Read',
      dataIndex: 'last_read_date',
      key: 'last_read_date',
      width: 120
    },
    {
      title: 'Source',
      dataIndex: 'source',
      key: 'source',
      width: 100,
      filters: [
        { text: 'History', value: 'History' },
        { text: 'Bookmarks', value: 'Bookmarks' }
      ],
      onFilter: (value: string, record: MangaEntry) => record.source === value
    },
    {
      title: 'Domain',
      dataIndex: 'domain',
      key: 'domain',
      width: 150
    },
    {
      title: 'Actions',
      key: 'actions',
      render: (_, record: MangaEntry) => (
        <Button 
          icon={<SearchOutlined />} 
          onClick={() => handleSearchSites(record.title)}
          size="small"
        >
          Find Sites
        </Button>
      )
    }
  ];

  return (
    <div className="App" style={{ padding: '20px', maxWidth: '1400px', margin: '0 auto' }}>
      <h1>📚 MangaTracker</h1>
      
      <Card title="Import Your Data" style={{ marginBottom: '20px' }}>
        <div style={{ display: 'flex', gap: '20px', flexWrap: 'wrap' }}>
          <div>
            <h4>Upload History.json</h4>
            <Upload
              accept=".json"
              beforeUpload={(file) => {
                handleHistoryUpload(file);
                return false;
              }}
              showUploadList={false}
            >
              <Button icon={<UploadOutlined />}>Upload History.json</Button>
            </Upload>
          </div>
          
          <div>
            <h4>Upload Bookmarks.html</h4>
            <Upload
              accept=".html"
              beforeUpload={(file) => {
                handleBookmarksUpload(file);
                return false;
              }}
              showUploadList={false}
            >
              <Button icon={<UploadOutlined />}>Upload Bookmarks.html</Button>
            </Upload>
          </div>
          
          <div>
            <h4>Upload Both Files</h4>
            <Upload
              accept=".json,.html"
              multiple
              beforeUpload={(files) => {
                const fileArray = Array.from(files);
                const historyFile = fileArray.find(f => f.name.includes('History'));
                const bookmarksFile = fileArray.find(f => f.name.includes('Bookmarks'));
                
                if (historyFile && bookmarksFile) {
                  handleBothUpload(historyFile, bookmarksFile);
                } else {
                  message.warning('Please select both History.json and Bookmarks.html');
                }
                return false;
              }}
              showUploadList={false}
            >
              <Button icon={<UploadOutlined />}>Upload Both</Button>
            </Upload>
          </div>
        </div>
        
        <div style={{ marginTop: '15px' }}>
          <label>Language: </label>
          <Select 
            value={language} 
            onChange={setLanguage}
            style={{ width: 120 }}
          >
            <Select.Option value="en">English</Select.Option>
            <Select.Option value="ja">日本語</Select.Option>
            <Select.Option value="es">Español</Select.Option>
            <Select.Option value="fr">Français</Select.Option>
            <Select.Option value="de">Deutsch</Select.Option>
          </Select>
        </div>
      </Card>
      
      <Card title={`Manga List (${mangaList.length})`}>
        <Table 
          dataSource={mangaList}
          columns={columns}
          rowKey="url"
          loading={loading}
          pagination={{ pageSize: 20 }}
        />
      </Card>
    </div>
  );
}

export default App;